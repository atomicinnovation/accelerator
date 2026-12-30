---
type: "plan"
id: "2026-12-30-PP-1109-apply-user-feedback-to-the-orchestration-skills"
title: "Apply the First Round of User Feedback to the Orchestration Skills Implementation Plan"
date: "2026-12-30T03:19:37+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1109"
parent: "work-item:PP-1109"
derived_from: ["codebase-research:2026-12-30-PP-1109-orchestration-skills-user-feedback"]
tags: ["skills", "orchestration", "work-items", "run-state"]
revision: "a6464a40df289231cdbed9344c0ad6ef8029b958"
repository: "accelerator"
last_updated: "2026-12-30T03:19:37+00:00"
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

It has seven phases. Phases 1 to 5 depend on no open question. Phase 6 waits
for Q3 and Phase 7 for Q1.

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

### Open, planned on the recommendation

A place that depends on an open question carries `[PENDING Qn]`. The questions
are in
`~/.local/share/accelerator/coordinator/skill-design/orchestration-feedback-questions.md`.

| Question | Planned on | Places | What changes if the answer differs |
|---|---|---|---|
| **Q1** Who changes an item's text at `W3`, `W4`, `W11`? | Option 1: `/stress-test-work-item` for `W3`, `/review-work-item` for `W4`'s fixes, `/update-work-item` for statuses; a new item lets `/update-work-item` tick and move criteria. | Phase 5, the interim sentence on `W11`; Phase 7, all changes except the search | **Option 2:** the `W11` and `W2` texts name the fix step of `/review-work-item`; no new item to wait for. **Option 3:** Phase 5's interim sentence on `W11` stays and Phase 7 changes only `W3` and `W4`; the criterion that needs the wait stays on the parent, as Phase 4 leaves it. |
| **Q2** Does an item's pull request carry the tracker's sync record? | Option 1: no, through a new item that lands before PP-1103. | Phase 2, `W1.1` step 3; Phase 5, `W13` | **Options 2 and 3:** nothing changes in this plan. See below. |
| **Q3** How does a deferred item's file reach `main`? | Option 1: a small pull request with only that file, before the item is marked deferred. | Phase 6, all of it | **Option 2:** Phase 6 becomes one sentence: the file stays behind, and a later sync pulls the issue. A draft still runs `W1.1` first, or there is no issue to pull. **Option 3:** Phase 6 changes the journal brief and `journal-pr.md` instead of adding a brief. |
| **Q5** Do two more lessons become items? | Option 2 | None | Nothing changes in this plan. |

**Q2 in detail.** The recommendation puts the change in its own item, so
PP-1109 keeps what its Dependencies assume: `W1.1` commits the sync record with
the promotion, and `merge_state_file.py` is the mitigation. The new item
replaces that clause of `W1.1` and gives `W13`'s result its route to `main`. If
that item lands first, Phase 2 leaves the clause out. The new item must block
PP-1103, so that no run happens in between.

**Q1 and the item's text.** Every option changes the first requirement and the
first criterion of PP-1109. The coordinator makes that edit, through a
work-item skill, once the user has answered. This plan does not.

## Readings of the Item

These readings keep the item's intent with the smallest change. None needs a
changed criterion beyond Q1.

- **Record keys.** "An item that joins with a tracker key uses it" covers every
  confirmed ID, including a number under a pattern without a tracker. Only an
  item with a draft ID, or with no ID yet, gets a run-local key.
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
  the parent. Phase 7 names the skill that does `[PENDING Q1]`.
- **`OW:208-209`.** "Wait until it is `done`" is what happens once `W13` is
  running, since `running` is not settled. The text gains the missing case:
  the tick that finds an item `landed` releases its dependents.
- **A parent's list of children keeps the draft ID** when a split-off item is
  promoted in its own workspace. The alias still resolves, and nothing is named
  after the draft, so the plan accepts it.

## What We're NOT Doing

- No change to a core work-item skill, to the CLI, to the result block's format
  or to `create-decision-journal`'s template.
- No new work item, and no edit to PP-1109.
- No change to PP-1098's gating text (`OW:165-174`, `glossary:179-182`,
  `set-up:35-41`).
- No change to `LP`'s `L3` (`LP:106-118`), which PP-1087 changes. See "Working
  with PP-1087".
- No new `run_state.py` command, no validation of statuses or keys, no
  migration of old run-state files and no reading of `created_as`.
- No route for `W13`'s result to `main`. This fault exists today and belongs to
  Q2.
- No purpose field on the record: a subagent gathers a target summary that the
  coordinator lacks (Phase 3).
- No CI lane for the skills' tests.

## Implementation Approach

The order is the research's, with its fourth and fifth phases each split so
that an open question holds up as little as possible. The deferred item's file
(Q3) and the text-changing skills (Q1) move to Phases 6 and 7.

Each phase is one commit, leaves the skills consistent, and can merge once the
phases before it have. In each phase the glossary changes first, then the
scripts test-first, then the other documents. Where a later phase completes a
rule, the earlier one says what holds until then.

If Q1 and Q3 are answered and Q1's new item has merged when Phase 5 ends, all
phases go in one pull request. Otherwise Phases 1 to 5 land first. Phase 6
follows the answer to Q3. Phase 7 is always last, because its search must read
the final text. PP-1109 is closed only after Phase 7.

New detail goes under `reference/`. `OW` gets short sentences that point there.
A test holds it below 19,000 bytes: its present size and about 1,100 bytes for
the sentences this plan adds. The number is a budget against slow growth, not a
limit of Claude Code. If a phase needs more, move detail to `reference/`; do
not raise the number.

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
    if is_closed_for_this_run(item):
        return item["status"] == "landed" and item["next"] in POST_LANDING_STEPS
    return item["status"] == "ready"


def _waits_on_a_deferred_item(
    wait: dict[str, object], items: dict[str, object]
) -> bool:
    item = items.get(wait.get("item"))
    return item is not None and is_deferred(item)
```

- `plan_tick` skips a wait for which `_waits_on_a_deferred_item` holds. Only
  *deferred* silences a wait: a landed item may still carry one. The wait stays
  in the register, where it says what the item was left waiting for.
- `_released` uses `is_settled`, and its stacking exception also requires
  `not is_deferred(items[dependency])`.

**File**: `.claude/skills/orchestrate-work/tests/test_run_state.py`

| Test | Kind |
|---|---|
| An item stacked on a deferred base that has a pull request is held | red |
| A wait on a deferred item is silent, for a time and for a condition | red |
| A landed item runs nothing but its post-landing steps (`W5`, `W12`, `L7`) | red |
| A wait on a landed item is still reported | pin |
| A deferred item is neither dispatched nor watched (`W5`, `L7`) | pin |
| A deferred item does not release its dependents at `W5` | pin |
| A dependent of a deferred item may still be prepared at `W4` (Q4) | pin |
| A done item runs nothing, even with `next` set | pin |
| An added item is dispatched once its dependencies settle | pin |

A *pin* passes before the change and guards a rule that holds today by
accident. It demands no production code. Write the red tests one at a time,
each with the code that turns it green.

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
| Deferred items are marked apart from the settled ones | red |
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

- `contributing.md`: one sentence. `item_status.py` is the one definition of
  what a run item status means, and `render_progress.py` imports it from its
  own location.
- `orchestrate-work/tests/test_documents.py` (new) reads the Markdown files of
  the five skills. First tests: the glossary has an entry line for `deferred`
  and for each status in `SETTLED`; `OW` is below 19,000 bytes.

### Success Criteria

#### Automated Verification

- [ ] Each red test was seen to fail for the reason it names, then passes
- [ ] No existing test was changed
- [ ] The three check commands under "Implementation Approach" pass
- [ ] `grep -n SETTLED .claude/skills/report-progress/scripts/render_progress.py`
      prints nothing

#### Manual Verification

- [ ] The glossary's new entries agree with the item's Glossary criterion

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
  `<key>` in paths. It never changes and is never a draft ID. An item that
  joins with a confirmed ID uses that ID; any other gets the next free
  run-local key, `new-1`, `new-2` and so on. Dependencies, `stacked_on`, waits,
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
same way. `waits/<id>` stays, since it names a wait.

#### 2. The explicit preparation set

**File**: `run_state.py`

```python
PREPARATION_STEPS = frozenset({"W1", "W1.1", "W2", "W3", "W4"})
```

`_released` tests `item["next"] in PREPARATION_STEPS`. Remove
`_is_preparation_step`.

| Test | Kind |
|---|---|
| A step that is not a preparation step waits (`W0`, `W1.2`, `W4.1`) | red |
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
| One run with `work_item` on every record shows the tracker key in the flow state, item lines, groups and waits, and still finds the events under the record key | red |
| The board shows the tracker key and never the record key | red |
| A `work_item` stored as a number is shown in groups and waits | red |
| An item without a `work_item` is shown by its key | pin |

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
> until this step has its tracker key.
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
>    act, name the branch at that commit from the tracker key, in the form
>    `/raise-pr` uses, so that `L1` adopts it.
> 4. If the waits register holds a wait for this item, set `status` `blocked`
>    instead of `ready`.
>
> If the tracker is unreachable (`tracker-unreachable`), nothing was sent:
> return `blocked` and leave `next` at `W1.1`. If the sync stops for the user,
> meets a conflict it cannot resolve or refuses for any other reason, return
> `needs-user` with the recovery the skill names. In particular, never repeat a
> run that reported `remote-may-exist`: it could create a second issue.

"And the tracker's sync record" in step 3 is `[PENDING Q2]`.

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
  first step in the same way as `W1.1` step 1.
- "Record the result": `next` is the following step, unless this step must run
  again; then leave it.

#### 6. Scheduling

**File**: `.claude/skills/orchestrate-work/reference/scheduling.md`

- After resolving the scope, give each item its record key.
- "Record each item": the record goes in as one `set`, never field by field,
  since a tick needs `status` on every record. Because its value is JSON, do it
  in a tick. The example gains `"work_item": "PP-1200"` and `"added": true`.
  State that `added` is written only for an added item, and that `depends_on`
  and `stacked_on` hold record keys. A tracker key there counts as an item
  outside the run and holds nothing.
- Preparation steps: list `W1`, `W1.1`, `W2`, `W3` and `W4`.
- Step plan: "**`W1.1` sync draft** — for every item with a draft ID, and for
  no other. Right after `W1` for an item the run creates; first in the plan of
  an item split off at `W2` and of an item already in scope as a draft."
- "Long external waits" point 3: an item with a draft ID runs `W1.1` before it
  is marked `blocked`, because a blocked item is never dispatched. `W1.1` marks
  it when it ends. Any other follow-up is marked at once.
- Releasing a wait: remove the wait and set its item `ready` only when the item
  is `blocked`. Leave the wait for a later tick when the item has any other
  status, since a `running` item set to `ready` is dispatched twice, and a
  second `W1.1` can create a second issue. Leave a follow-up's external wait,
  too, while the item is still at `W1.1`.
- A draft in scope that also exists in another working copy: tell the user not
  to sync it there until this item's pull request has merged. A second
  promotion would create a second issue.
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
- Watch status 0 with `--merge`: set `next` first and the status `landed`
  second. In the other order, an interruption leaves a landed item at `L7`,
  which the tick no longer dispatches, so its `W13` would never run.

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
- `CDJ` step 3: `relates_to` names each item in scope that has a confirmed ID.
  A closing entry adds the items that joined or got their key later.

#### 9. Document tests

- No Markdown file of the five skills contains `items/<id>` or `created_as`.
- In `steps.md`'s table, `W1`, `W1.1`, `W2` are consecutive rows, and `W13`
  comes after `W12`.
- `scheduling.md` names every step in `run_state.PREPARATION_STEPS`.

### Success Criteria

#### Automated Verification

- [ ] Each red test was seen to fail for the reason it names, then passes
- [ ] The three check commands pass
- [ ] The phase's diff changes no line of `LP`'s `L3`

#### Manual Verification

- [ ] Read `steps`, `scheduling` and `AWI` for the three kinds of draft item
      (created, split off, already in scope): each gets its tracker key before
      any branch, document or pull request
- [ ] An item with a confirmed ID meets no new step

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

The section ends with the worked example. It uses an invented item, so that no
reader can know it from elsewhere:

> **Example of a target summary**
>
> - **What it is for.** PP-212, "Keep the form when an upload fails". Today a
>   failed upload reloads the page and the user loses everything they typed.
>   The item keeps the text and sends the file again by itself.
> - **Where it sits in the run.** PP-215 (upload progress bar) and PP-218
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
  example. Scope, wait-check, journal and diagnosis briefs do not carry it,
  since their subagents ask nothing.
- `questions.md`, per question: `Class`, then the headings **Target summary**
  (with its four parts as prompts), **Context**, **Problem**, **Options**,
  **Recommendation** and **Other information**.

#### 3. Where the coordinator gets its target summary

The coordinator reads questions files and nothing longer, so decisions that
start outside a step need a file too.

- **Checkpoints and approvals.** `AWI` and `LP`: when the authority block calls
  for a checkpoint, or, in `LP`, the brief says PR review was chosen, the
  subagent also writes the go-ahead as a question in the step's questions file.
  It sets `items/{item}/questions` and `items/{item}/needs_user` as for any
  question, so that the report still shows it after a compaction. The outcome
  stays `done`, and the result block's `needs-user:` line names the question.
  No subagent resumes to clear `needs_user`, so the coordinator unsets it when
  the user has answered.
  `OW:224` and section 5's "Approval" then read that file instead of showing a
  one-line summary and paths.
- **The coordinator's own decisions** (a merge the user must make, a closed
  pull request, a repeated failure, a wait or a deferral). The coordinator
  writes the summary itself when it holds all four parts. Otherwise it
  dispatches a new brief in `briefs.md`, "Preparing a decision": the subagent
  reads the item's record, events, work item and the artefact, and writes one
  question to `<run dir>/items/<key>/questions/<decision>.md` from the
  template. It changes nothing else.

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
- Each document that must refer contains "decision protocol": `OW`, `set-up`,
  `involvement`, `AWI` and `LP`.

The first two fail on the old text. The third fails for `set-up`, `involvement`
and `LP` only. All text checks collapse whitespace first, since the documents
wrap.

#### 6. The check with a fresh subagent

Start one general-purpose subagent with no other context. Give it only the text
below and tell it to open no file and run no command:

1. This summary of the run: "The run takes three items about file uploads to
   merged pull requests: PP-212, PP-215 and PP-218. PP-212 goes first. PP-215
   and PP-218 have finished their preparation. Nothing has merged yet."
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
| What depends on it, and what does it wait for? | PP-215 and PP-218; nothing. |
| What is its current step? | The review of its plan (`W8`). |
| What led to the decision? | The review found that a lost reply makes the retry store the file twice. |
| What does the artefact say? | Phase 2 sends the same file again up to three times, with nothing to recognise a repeat. |
| Which option do you choose, and did you lack anything? | Any reasoned choice; nothing missing. |

If an answer is wrong or something was missing, improve the example (and the
definition, if that is the cause), then repeat with a new subagent. Record the
answers in the pull request's description.

### Success Criteria

#### Automated Verification

- [ ] The document tests were seen to fail on the old text, as noted above,
      then pass
- [ ] The three check commands pass, with `OW` below 19,000 bytes

#### Manual Verification

- [ ] The fresh subagent answers all six questions as expected
- [ ] Reading the definition, `briefs` and `questions` side by side shows the
      same five elements and the same parts of the target summary
- [ ] No other passage restates an element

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
- **Hand-over**: it passes on the obligation to finish added items.
- **Follow-up item**: an added item, finished in the run unless the user defers
  it.

#### 2. Adding an item

**File**: `scheduling.md`, a new section "Adding an item", which "Resolving the
scope", "Long external waits" and "New work found on the way" refer to:

> Scope is the user's at every involvement level: propose, and add only what
> they agree to. A proposal they decline is not added. For each item agreed:
>
> 1. Choose its record key, its place in the dependency graph and its step
>    plan.
> 2. Record it with `run_state.py set <run dir> items/<key> '<json>'`, with
>    `"added": true`, and with `work_item` when it already has an ID.
> 3. Record the decision in the journal.
>
> From then on it is scheduled like any other item, and the run is not finished
> until it is settled or the user defers it.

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
document keeps that paragraph. The coordinator takes the ID from the file's
name and everything else from the questions file, so it needs no step report. A
step still writes only its own item's record.

`W11` gains one sentence, so that the parent can land: "A criterion that a
follow-up item was split off to verify does not stop this item. Leave it
unticked and the work-item status as it is, name the follow-up in the step
report, and return `done`." Phase 7 replaces it when a skill can move the
criterion.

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
4. When the wait ends, release it as Phase 2's rule says, and set the run item
   status with
   `run_state.py set <run dir> items/<key>/status ready`. The brief of its next
   step then says `Set the work-item status first: ready`, and that step does
   so through `/update-work-item`.
5. A wait that cannot end within the run is never carried over silently. Put it
   to the user, by the decision protocol: keep the run open and wait, or defer
   the follow-up. Ask when the split is agreed, if the expected date is already
   later than the rest of the run needs. Otherwise ask when only such waits
   remain. Ask again only if the expected date passes.

`briefs`' step brief gains the optional line of point 4. `AWI` obeys it before
the step.

#### 5. Deferring an item

**File**: `scheduling.md`, a new section:

> Only the user defers. When an item reports `needs-user`, `blocked` or
> `failed`, put it to them; they answer it or defer it. Until then the run is
> not finished.
>
> 1. If other items depend on it, name them in the same decision. The user
>    defers them too, or says how to re-plan them. A dependent left as it is
>    would be prepared and then held at `W5` for good. Re-plan with
>    `run_state.py set <run dir> items/<key>/depends_on '<json>'`.
> 2. Let a step that is running return first. Stop the item's watch, if one
>    runs: it could still merge the pull request. If it has merged, the item is
>    landed, not deferred.
> 3. Record it with `run_state.py set <run dir> items/<key>/status deferred`.
>    Leave its wait, its workspace and any open pull request as they are.
> 4. Append a journal entry that names the item, the user's words deferring it,
>    the reason, what was left open, and where the item's file is: its
>    workspace, or a `split-off/` folder in the run directory. Whatever holds
>    the only copy of the file is kept.
>
> If the user takes a deferred item back into the run, set its status to
> `blocked` when its wait still stands, and to `ready` otherwise.
>
> An item whose change has merged is never deferred. If its `W13` or `W14`
> fails, is blocked or needs the user, and the user leaves it there, set it
> back to `landed` with `next` `null`.

#### 6. The coordinator

**File**: `OW`

- Tick step 3: for a follow-up released from its wait, see "Long external
  waits".
- Tick step 7 and section 6: finished means every item is settled or deferred.
- Result table: `blocked` adds "If the wait cannot end within the run, ask the
  user: wait or defer". `failed` twice asks the user to answer or defer.
- "Finishing the run" keeps its steps and changes its opening:

> The run is finished only when every item in it, from the start or added, is
> settled or deferred by the user. Let any `W13` and `W14` still running return
> first. Then render the final report and append a closing entry to the
> decision journal: what landed, and each added item with its outcome or its
> deferral.

"What was split off, what waits remain" goes.

#### 7. Hand-over

- `hand-over.md`: a new section after "Waiting on the user": "Items added
  during the run", one line per item with its work-item ID, record key, status
  and any deferral with its reason, or "None". It ends: "The session that takes
  over this run must finish every added item that is not settled or deferred."
- `recovery` "Hand-over" step 2: fill that section from the report's `added:`
  line and the journal's deferrals. "After a restart" item 2: the hand-over
  lists what must still be finished. Item 3: when the journal says an item was
  agreed and no record exists for it, the session stopped in between. Record it
  now; a split-off item's file is in its parent's `split-off/` folder.

#### 8. Other documents

- `steps` `W14`: a deferred item that cites a path also keeps the workspace.
- `CDJ`: a deferral is an ordinary entry, with the user's words. The closing
  entry lists the added items. The template does not change.
- `AWI:204-205`: a problem outside the item goes in the step report, which the
  coordinator never reads. Add: when it needs an item of its own, also propose
  the item as a `scope` question in the questions file and name it in the
  result block's `needs-user:` line. The step's outcome does not change. The
  coordinator reads the questions file whenever that line is not `none`, and
  unsets `needs_user` after the answer (`OW:224`, from Phase 3).

#### 9. Document tests

- `hand-over.md` has the section on added items.
- `scheduling.md` contains the commands `items/<key>/status deferred`,
  `items/<key>/status blocked` and `"added": true`.

### Success Criteria

#### Automated Verification

- [ ] The document tests were seen to fail on the old text, then pass
- [ ] The three check commands pass, with `OW` below 19,000 bytes

#### Manual Verification

- [ ] Follow a follow-up item through the text from `W2` to `done`, once with
      "wait" and once with "defer": each step names who acts and with which
      command, and none needs a file the coordinator may not read
- [ ] No passage closes a run with an item that is neither settled nor deferred
- [ ] The parent is settled in the run in both cases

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
- `scheduling`: "Adding an item" and "Resolving the scope" name
  `/create-work-item`, run as step `W1` in a subagent. The coordinator loads no
  workflow skill.
- `steps` `W4`: the `ready` it sets is the work-item status, through
  `/update-work-item`.
- `steps` `W11`: the `done` it sets is the work-item status, through
  `/update-work-item`. Until Phase 7 it also says `[PENDING Q1]`: "No work-item
  skill ticks a criterion yet. Until one does, change `[ ]` to `[x]` by hand,
  and nothing else: this is the one exception to the rule." Without it, the
  rule above would leave `W11` no way to do its work.
- `steps` `W13`: `/sync-work-items --target <work_item>`, never without a
  target. An untargeted sync promotes every draft and moves the sync record's
  own timestamp, which `merge_state_file.py` reports as a conflict. How the
  result reaches `main` is not covered here `[PENDING Q2]`.
- `steps` `W14` and `AWI:173-176`: `done` at `W14` is the run item status, set
  with `run_state.py set <run dir> items/<key>/status done`. It is not the
  work-item status, which `W11` set.
- `LP` `L4`/`L5` and "repair": the brief's common ending already carries the
  rule, so they do not change.
- Document test: `OW`, `briefs.md` and `AWI` each contain the hand-edit rule.

### Success Criteria

#### Automated Verification

- [ ] The document test was seen to fail on the old text, then passes
- [ ] The three check commands pass, with `OW` below 19,000 bytes

#### Manual Verification

- [ ] Every passage in the research's R1 table is done, except the text changes
      of `W3`, `W4` and `W11`
- [ ] Every "status" in `steps` says which of the two statuses it means

---

## Phase 6: A Deferred Item's File Reaches Main `[PENDING Q3]`

### Overview

A deferred item raises no pull request of its own, so its file would be lost
with its workspace. Before the item is marked deferred, a small pull request
lands the file.

### Changes Required

- `scheduling` "Deferring an item", before step 3: "If the item's file, or its
  current text, is not on the default branch, land it first: dispatch 'Landing
  a deferred item's file' (`briefs.md`). Set the item `paused`, with
  `paused_for` `deferral`, until that pull request has merged."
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
- `recovery`, "After a restart": also restart the watch of the `deferral_pr` of
  every item `paused` for `deferral`.
- The coordinator runs the watch on it as for the journal PR, under the same
  merge authority and required checks. When it merges, it sets `deferred`. The
  journal entry names the pull request.
- An item that still has a draft ID runs `W1.1` first: no pull request is
  raised for a draft. While the tracker is unreachable the item stays
  `blocked`, and the run stays open.
- `glossary` "Deferral": the item's file is on the default branch before the
  item is `deferred`.

### Success Criteria

#### Automated Verification

- [ ] The three check commands pass, with `OW` below 19,000 bytes

#### Manual Verification

- [ ] Q3 is answered, and the text follows the answer (see the table above)
- [ ] The pull request cannot carry any file but the work item's and its own
      description
- [ ] The text agrees with `L1`'s refusal of draft IDs

---

## Phase 7: The Skills That Change an Item's Text `[PENDING Q1]`, Then the Search

### Overview

Names the skill for the last three kinds of change, then searches the finished
text as the item asks.

**Before starting:** Q1 is answered and PP-1109's requirement and first
criterion agree with the answer. Under option 1, the new item for
`/update-work-item` has merged; check that skill's text for the operations'
real names.

### Changes Required

#### 1. The mapping `[PENDING Q1]`

- `steps` `W3` and `AWI` section 4, step 5: `/stress-test-work-item` itself
  applies the agreed changes to the item.
- `steps` `W4`: `/review-work-item` itself applies the fixes; the `ready`
  work-item status still goes through `/update-work-item`.
- `steps` `W11`: `/update-work-item` ticks each criterion the validation shows
  met, and sets the work-item status `done` only when all are met. The two
  interim sentences, from Phases 4 and 5, go.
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

- [ ] The three check commands pass, with `OW` below 19,000 bytes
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
not replace reading. A test that starts to block good wording should be
removed, not worked around.

### Manual testing

1. The fresh subagent's reading of the worked example (Phase 3).
2. Following three draft items and one follow-up through the text (Phases 2
   and 4).
3. The full search (Phase 7).

A live run is PP-1103's job. No phase starts an orchestration run or a headless
session.

## Performance Considerations

None for the scripts. The coordinator's context is the scarce resource: `OW`
stays below 19,000 bytes, and "Preparing a decision" costs one short subagent
where the coordinator would otherwise read several files.

## Migration Notes

None. New fields are optional, and an old record keeps its key, which is its
work-item ID.

## References

- Work item: `meta/work/PP-1109-apply-the-first-round-of-user-feedback-to-the-orchestration.md`
- Research: `meta/research/codebase/2026-12-30-PP-1109-orchestration-skills-user-feedback.md`
- Dispatch and release: `.claude/skills/orchestrate-work/scripts/run_state.py:45-47`, `:157-181`, `:239-267`
- Report: `.claude/skills/report-progress/scripts/render_progress.py:21-32`, `:73-165`
- Import after `sys.path.insert`: `.claude/skills/explore-pr/scripts/build.py:40`
- Draft promotion and its refusals: `skills/work/sync-work-items/SKILL.md:749-783`
- Related items: PP-1087 (`L3`), PP-1093 (sync-record merge helper), PP-1098
  (skill script gate), PP-1102 (first version), PP-1103 (the trial)
