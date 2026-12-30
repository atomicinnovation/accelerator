# Scope, dependency graph and step plans

Terms are defined in `glossary.md`. Delegate the reading: a scope of more
than a handful of items is resolved by one subagent that writes
`<run directory>/scope.md` and returns a result block, so the items' bodies
never enter the coordinator's context.

## Resolving the scope

A scope is any combination of:

- one work item and its unimplemented dependencies, followed transitively
  through `blocked_by` and the links in its body;
- every item under a parent, recursively (`accelerator work list
  --hierarchy` shows the tree);
- an explicit list of items;
- a filter on status, tag, kind or priority, through `accelerator work
  list` with the filter flags `/list-work-items` documents;
- a free description: propose the items to create (title, kind, one-line
  summary, dependencies) and create them only once the user agrees, as
  step `W1` of each.

Then:

1. Resolve to a concrete list of item ids and titles, and show it.
2. Leave out items whose status is `done`; say which were left out.
3. Flag items blocked from outside the scope (a dependency outside it that
   is not done) and propose whether to include the dependency, wait for
   it, or drop the item.
4. Give each item its record key, as the glossary says.

A draft in the scope may also exist, uncommitted, in another working copy, such
as the main checkout. Tell the user not to sync it there, and to remove that
copy once the merged item has arrived, before the next sync. The merge does not
remove it, and a second promotion would create a second issue. Repeat this in
the closing report.

## The dependency graph

Build it from each item's `blocked_by` and `blocks` fields and the
dependencies its body names. Then:

- Group items into lanes: a lane is a chain where each item depends on the
  one before. Independent lanes run in parallel within the parallelism
  budget.
- Give each item an `order` (lower runs first): items that unblock most
  others first, then by priority.
- Propose stacking where a dependant could start implementing on its
  dependency's branch before that merges, and say what stacking costs
  (rebases after each merge below it).
- Present the lanes and order as a short list and agree them with the user.

Record each item with one `run_state.py set <run dir> items/<key> '<json>'`,
never field by field: a tick needs a `status` on every record. The value is
JSON, which the gating hook does not allow, so run the command in a tick, where
it needs no permission prompt. For example, `items/new-1`:

```json
{
  "title": "…",
  "work_item": "PP-1200",
  "added": true,
  "status": "ready",
  "next": "W4",
  "order": 1,
  "lane": 1,
  "level": 2,
  "depends_on": ["…"],
  "stacked_on": "…",
  "steps": ["W3", "W4", "W5", "W6", "W8", "W9", "W10", "W11", "W12", "W13", "W14"],
  "reasons": {"W3": "uncertain: depends on an unfamiliar external API"}
}
```

Leave out `work_item` for an item that does not exist yet: `W1` records it.
Write `added` only for an added item. `depends_on` and `stacked_on` hold record
keys, never a draft ID: translate each ID from `blocked_by` when you record the
item. A draft ID would match only until `W1.1`, and then release the item too
early.

`run_state.py tick` releases an item's preparation steps (`W1`, `W1.1`, `W2`,
`W3`, `W4`) regardless of dependencies. From `W5` onwards, landing steps
included, it holds the item until every dependency in the run is settled, or,
for a stacked item, until the dependency it stacks on has a pull request. A
stacked item's watch (`L7`) waits until that dependency is settled.

## The step plan

The full pipeline is in `advance-work-item`. For each item decide:

- **`W1`** — only if the item does not exist yet.
- **`W1.1` sync draft** — for every item with a draft ID, and for no other.
  Right after `W1` for an item the run creates; first in the plan of an item
  split off at `W2` and of an item already in scope as a draft.
- **`W2` refine** — when the item is too big to finish in a reasonable
  time, needs splitting, or its criteria need a long external wait (see
  below).
- **`W3` and `W7` stress tests** — score the item, and later its plan, for:
  - **uncertainty**: unknowns, open questions, external dependencies, new
    territory for the codebase;
  - **intricacy**: many moving parts, concurrency, security, data
    migration, change across components.

  High on either: stress-test, then review. Low on both: review only.
  Work items get a stress test more readily than plans. Decide `W7` after
  `W6`, when the plan exists. Record each choice and its reason in the
  item's `reasons` and in the decision journal.
- **`W13` sync** — only if a tracker integration is configured
  (`accelerator config work integration --fail-safe`).

When `L1` refuses an item because it still has a draft ID, set the item's `next`
to `W1.1` and its status to `ready`, and let the brief of that `W1.1` name `W12`
as the step that follows. The user has nothing to decide.

## Long external waits

An item must finish in a reasonable time. When its criteria need a long
wait outside the team's control (later runs of something, a release, a
date, another team):

1. Split it at `W2`: one item delivers the change; a follow-up item
   verifies it once a stated condition holds.
2. Add a wait for the follow-up to the waits register:

   ```json
   {
     "item": "<follow-up key>",
     "waits_for": "…",
     "unblocker": "who can end the wait",
     "user_action": "what the user can do now, or nothing",
     "expected": "when it is expected",
     "trigger": {"at": "<UTC time>"}
   }
   ```

   or `"trigger": {"condition": "<what must hold, and how to check it>"}`.
3. Mark the follow-up `blocked` at once, unless it has a draft ID. A blocked
   item is never dispatched, so an item with a draft ID runs `W1.1` first, and
   `W1.1` marks it `blocked` when it ends.

## An unreachable tracker

When `W1.1` returns `blocked`, add a wait for its item. The trigger is the
condition that `accelerator work sync --preview --target <an item the tracker
holds>` does not report the tracker unreachable. The preview changes no work
item.

## Releasing a wait

When a tick reports a wait `due`, or a check finds that its condition holds:

1. If its item is still at `W1.1` and the wait is not for the tracker, leave it
   for a later tick.
2. If its item is `blocked`, let the item continue (below), as if this wait were
   gone.
3. Remove the wait: `run_state.py unset <run dir> waits/<id> --as coordinator`.
   This is all there is to do when the item has any other status, or when the
   wait names no item.

Keep this order: after an interruption the tick reports the wait again. Never
set a `running` item `ready`: it would be dispatched twice, and a second `W1.1`
can create a second issue.

## Letting an item continue

After a released wait or a go-ahead, set the item's status to `blocked` while a
wait for it stands, and to `ready` otherwise. One exception: at `W1.1` only a
wait for the tracker holds an item. Its other waits begin after that step. An
item with no next step becomes `done`. None of this is done to an item whose
step still runs.

## New work found on the way

When a step reports a problem outside its item's scope, propose a new item
(title, kind, why, where it goes in the graph) to the user. Scope is the
user's at every involvement level: add the item to the run only once they
agree, and record the decision in the journal.
