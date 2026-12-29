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

Record each item with `run_state.py set <run dir> items/<id> '<json>'`:

```json
{
  "title": "…",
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

`run_state.py tick` releases an item's preparation steps (`W1`–`W4`)
regardless of dependencies. From `W5` onwards, landing steps included, it
holds the item until every dependency in the run is settled, or, for a
stacked item, until the dependency it stacks on has a pull request. A
stacked item's watch (`L7`) waits until that dependency is settled.

## The step plan

The full pipeline is in `advance-work-item`. For each item decide:

- **`W1`** — only if the item does not exist yet.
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

## Long external waits

An item must finish in a reasonable time. When its criteria need a long
wait outside the team's control (later runs of something, a release, a
date, another team):

1. Split it at `W2`: one item delivers the change; a follow-up item
   verifies it once a stated condition holds.
2. Add a wait for the follow-up to the waits register:

   ```json
   {
     "item": "<follow-up id>",
     "waits_for": "…",
     "unblocker": "who can end the wait",
     "user_action": "what the user can do now, or nothing",
     "expected": "when it is expected",
     "trigger": {"at": "<UTC time>"}
   }
   ```

   or `"trigger": {"condition": "<what must hold, and how to check it>"}`.
3. Mark the follow-up `blocked`. When a tick reports the wait `due`, or a
   `check` finds the condition holds, remove the wait and mark the
   follow-up `ready`.

## New work found on the way

When a step reports a problem outside its item's scope, propose a new item
(title, kind, why, where it goes in the graph) to the user. Scope is the
user's at every involvement level: add the item to the run only once they
agree, and record the decision in the journal.
