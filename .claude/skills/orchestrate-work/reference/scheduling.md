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
  summary, dependencies), and add those the user agrees to ("Adding an item").
  `/create-work-item` creates each one, as its step `W1` in a subagent.

Then:

1. Resolve to a concrete list of item ids and titles, and show it.
2. Leave out items whose status is `done`; say which were left out.
3. Flag items blocked from outside the scope (a dependency outside it that
   is not done) and propose whether to include the dependency, wait for
   it, or drop the item.
4. Give each item its record key, as the glossary says.

The scope grows with each item the run adds.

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
JSON, which the gating hook does not allow, so run the command in a turn that
invoked this skill, where it needs no permission prompt, and before that turn's
`run_state.py tick`. For example, `items/new-1`:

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
Write `added` only for an added item. When the item's file is not on the default
branch, `item_file` holds its absolute path: name it in the item's briefs until
the file is in the item's own workspace. `depends_on` and `stacked_on` hold
record keys, never a draft ID: translate each ID from `blocked_by` when you
record the item. A draft ID would match only until `W1.1`, and then release the
item too early.

`run_state.py tick` releases an item's preparation steps (`W1`, `W1.1`, `W2`,
`W3`, `W4`) regardless of dependencies. From `W5` onwards, landing steps
included, it holds the item until every dependency in the run is settled, or,
for a stacked item, until the item it stacks on has a pull request. A stacked
item's watch (`L7`) waits until that item has merged. An item that depends on,
or is stacked on, a deferred item is not released at all: the tick prints
`stuck` for it.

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

**Sending a draft back to `W1.1`** is needed when `L1` refuses an item because
it still has a draft ID, and when a draft past `W1.1` is deferred. In one `set`,
set the item's `after_sync` to its `next` (`W12` after `L1`), its `next` to
`W1.1`, and its status to `ready`. `W1.1` goes on at `after_sync`. If `next` is
already `W1.1`, leave `after_sync` as it is. The user has nothing to decide.

## Adding an item

Scope is the user's at every involvement level: propose, and add only what they
agree to. A proposal they decline is not added. For each item agreed:

1. Record the decision in the journal, before anything else, with the item's
   title, kind, purpose and dependencies. After an interruption it is the only
   trace of what the user agreed.
2. Choose its record key, its place in the dependency graph and its step plan.
   An item to create starts at `W1`: a subagent runs `/create-work-item`, never
   you. A split-off item starts at `W1.1` when it has a draft ID.
3. Record it with `run_state.py set <run dir> items/<key> '<json>'`, with
   `"added": true`, and with `work_item` when it already has an ID. If another
   record holds the same ID, put the clash to the user first. Check again when a
   `W1` returns with a new ID.

From then on it is scheduled like any other item, and the run is not finished
until it is settled or the user defers it.

**A split-off item** is journalled when the user agrees to the split, and
recorded when the parent's `W2` returns `done`. The parent's `split_off` names
the folder that holds the files. Record each file there that no record's
`item_file` names: its ID is in the file's name, and everything else is in the
questions file of that `W2`. A follow-up's `depends_on` holds the parent's
record key. Then unset the parent's `split_off`, before the next `run_state.py
tick`.

## Long external waits

An item must finish in a reasonable time. When its criteria need a long
wait outside the team's control (later runs of something, a release, a
date, another team):

1. Split it at `W2` with `/refine-work-item`: the parent delivers the change,
   and a follow-up item verifies it once a stated condition holds. The parent is
   settled in this run, whatever happens to the follow-up.
2. Add a wait for the follow-up to the waits register, under the record key you
   choose for it:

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
   Only then record the follow-up, as an added item ("Adding an item"). In the
   other order, a tick between the two could dispatch it with no wait.
3. Its `blocked` is two records. The parent's `W2` has set the work-item status
   through `/update-work-item`. The run item status becomes `blocked` with
   `run_state.py set <run dir> items/<key>/status blocked`, which `W1.1` runs
   when it ends: a blocked item is never dispatched, so a follow-up with a draft
   ID is recorded `ready`. Without a `W1.1`, record it with `"status":
   "blocked"` from the start.
4. When the wait ends, release it ("Releasing a wait"). The item's next step
   then sets its work-item status `ready` through `/update-work-item`; its brief
   need not say so.
5. A wait that cannot end within the run is never carried over silently. Put it
   to the user, by the decision protocol: keep the run open and wait, or defer
   the follow-up ("Deferring an item"). Ask when the split is agreed, if the
   expected date is already later than the rest of the run needs. Otherwise ask
   when only such waits remain. If they choose to wait, say so in the wait's
   `user_action`, and ask again only if the expected date passes.

## An unreachable tracker

When `W1.1` returns `blocked`, add a wait for its item. The trigger is the
condition that `accelerator work sync --preview --target <an item the tracker
holds>` does not report the tracker unreachable. The preview changes no work
item.

## Releasing a wait

When a tick reports a wait `due`, or a check finds that its condition holds:

1. If its item is still at `W1.1` and the wait is not for the tracker, leave it
   for a later tick.
2. If its item is `blocked`, let the item continue (below), with `--released
   <id>`.
3. Remove the wait: `run_state.py unset <run dir> waits/<id> --as coordinator`.
   This is all there is to do when the item has any other status, or when the
   wait names no item.

Keep this order: after an interruption the tick reports the wait again. Never
set a `running` item `ready`: it would be dispatched twice, and a second `W1.1`
can create a second issue.

## Letting an item continue

After a released wait or a go-ahead, run `run_state.py continue <run dir> <key>
--as coordinator [--released <wait id>]`. In one write it ends the item's
question, and sets the item `blocked` while another wait for it stands, `done`
when it has no next step, and `ready` otherwise. No wait holds an item at `W1`
or `W1.1`: its waits begin after those steps, and an unreachable tracker blocks
it again by itself. The command refuses an item whose step still runs or that
has landed. An item that is `blocked` or `failed` and stays in the run after the
user has answered an open decision about it continues the same way.

## An item that nothing moves

The tick prints `stuck <key>` for an item that no step, wait, question or hold
can move. Unless an agent already diagnoses its failure or prepares its
question, find which of these it is, and act:

- **It is `blocked` and has no wait.** Add its wait again if what it waited for
  still holds it. Otherwise let it continue.
- **It depends on, or is stacked on, a deferred item.** Ask the user, as an open
  decision of this item: take the other one back, re-plan this one, or defer it
  too. To re-plan it, set its `on_hold` to `unstacking` when its branch holds
  commits of the deferred item, set its `depends_on`, and then unstack it
  ("Deferring an item").
- **It is `failed`.** Go on as SKILL.md, section 4, says for that outcome.
- **It has no next step.** Take the step from its `steps` and its step reports.

## Deferring an item

Only the user defers. Put an item to them when it reports `needs-user`, or
`failed` twice: they answer it or defer it. A `blocked` item is reported at
once, and becomes a choice between waiting and deferring as "Long external
waits" says. Until then the run is not finished.

**When the user asks to defer an item**, set its `open_decision` before you do
or ask anything else. While one is set, the tick starts no watch of the item's
pull request, and a watch that runs ends before it merges. If the user drops the
deferral before step 3 has set any hold, unset it. Later than that, take the
item back ("Taking a deferred item back"), and ask, as an open decision of this
item, which of its dependents still depend on it. Those keep it in their
`depends_on`, so none is watched before it has merged.

**A step the deferral needs** is a `W1` or a `W1.1`, since the file cannot land
without them, or a `W2` whose split the user has agreed to, since it makes the
agreed items. Let it finish, with a resume agent if it was interrupted, and put
its questions to the user. The deferral overtakes every other step of the item:
it answers that step's question, and the step gets no new agent.

1. If other items depend on it, name them in the same decision, with those
   stacked on it, directly or through another item, and with the items split off
   it that the user has agreed to and that have no record yet. The user defers
   them too, or says how to re-plan them. A dependent left as it is would be
   prepared and then `stuck` at `W5`.
2. Append a journal entry that names the item, the user's words deferring it,
   the reason, what is left open, what they decided about each dependent, and
   where the item's file is: its workspace, or a `split-off/` folder in the run
   directory. Whatever holds the only copy of the file is kept until step 5 has
   landed it.
3. Hold the items: `run_state.py set <run dir> items/<key>/on_hold <reason>`.
   First each item that stays and is stacked on one to defer, directly or
   through another, with the reason `unstacking`. Last the items to defer, with
   the reason `deferral`, so that an interruption never leaves one of the others
   free to land the deferred commits. Then unset the `open_decision` that asked
   for the deferral.
4. Bring what still runs to an end:
   - If the watch of a held item's own pull request still runs, it ends by
     itself. Wait for its last line. If that is `merged`, see the last point
     here. For any other end, only set the item `ready`.
   - Let a running step of a held item return. A live session counts as one: ask
     the user to end it, and if they stopped it halfway, let the item continue:
     the hold still stops it. For an item to defer, do not act on the result of
     a step that the deferral overtakes. Name any open question in a journal
     entry, and set the item `ready` if it is still `running`, or at a `W2`
     whose split was not agreed to.
   - Record the items in its `split_off` ("Adding an item"), each as the user
     decided in step 1, and put its `proposals` to the user.
   - If its own pull request has merged after all, it is landed, not deferred.
     Set its `next` to `W13` (or `W14`) and its status to `landed` in one `set`,
     say so in a new journal entry, unset `unstacking` on each item that is not
     stacked, directly or through another, on one still held for its deferral,
     then unset its own hold, and go on only with the others. If dependents were
     to be deferred with it, ask whether that still stands, as an open decision
     of theirs, and keep their hold until the user answers.
5. Land the item's file on the default branch (below), and go on only when it is
   there. The item stays on hold meanwhile, and so do those stacked on it. An
   item that is already `deferred` has passed this step and the next.
6. Record the deferral with `run_state.py set <run dir> items/<key>/status
   deferred`. Leave its `needs_user`, its wait, its workspace and any open pull
   request of its own as they are.
7. Re-plan each dependent that stays with `run_state.py set <run dir>
   items/<key>/depends_on '<json>'`, then unstack the held ones (below).
8. Unset the deferred item's `on_hold`, unless its reason is `take-back`: then
   go on with "Taking a deferred item back". An interruption before this repeats
   the steps from step 4, which does no harm.

**On a `held` line**, go on at step 4, unless one of these holds for an item of
this deferral:

- an agent is at work on it, or a live session on it is open;
- a question about the deferral is open on it: an `open_decision` about the
  deferral, the unstacking, the take-back or the landing of the file, or the
  status `needs-user` at a step the deferral needs. A question from any other
  step does not count, and neither does a go-ahead, whether the item is to be
  deferred or unstacked;
- the watch of its `deferral_pr` runs;
- a wait stands for the tracker, or for the merge of its `deferral_pr`.

No other question, wait or watch holds the deferral up.

**Landing the item's file.** A deferred item raises no pull request of its own,
so its file would be lost with its workspace. Take these in order:

1. When the item is not created yet or has a draft ID, dispatch its `W1` or its
   `W1.1` first, with no checkpoint: no pull request is raised for a draft, and
   the tick passes over a held item, so you do not wait for a `dispatch` line.
   When a draft's `next` is a later step, send it back to `W1.1` first ("The
   step plan"). Put a question or a failure of that step to the user, also one
   from before the deferral: the file cannot land without an answer. While the
   tracker is unreachable, the item stays on hold and the run stays open ("An
   unreachable tracker"). Once that wait is released, the `held` line brings you
   back here.
2. When the item has no `deferral_pr`, dispatch "Landing a deferred item's file"
   (`briefs.md`), and record the agent in `items/<key>/agent`. It raises a pull
   request that holds the file alone, and records its number in `deferral_pr`,
   never in `pr`, which is the item's own. If it returns `done` with `pr: none`,
   the default branch already holds the file and its text: the file is landed. A
   question of this brief is put to the user as an open decision.
3. When it has a `deferral_pr`, check that pull request, and never raise a
   second one beside it. If it has merged, go on at step 5. If it was closed
   without a merge, remove any wait for its merge, and ask the user, as an open
   decision: for a new one, unset `deferral_pr` and go back to step 2. If it is
   open, watch it as `journal-pr.md` says of the journal PR, with `--subject
   <key>`: under the same merge authority, required checks and approval. An
   approval of it goes into the journal, never into `approved`, and covers only
   the text the user has seen: ask again when a repair has changed the file. A
   wait for the user's merge names the item, and ends when the pull request is
   merged or closed.
4. When the watch ends with failing checks, a refused merge, requested changes
   or a base that moved, dispatch the same brief again, with the number and the
   watch's last line. Never use `/land-pr update` or `repair` here: both set the
   item `ready` for its watch, and the run could then merge the item the user
   deferred. For any other end of the watch, do as for an item (`landing.md`,
   "The watch's exit status"), but ask the user in place of setting the item's
   status.
5. When it has merged, name it in a journal entry, and remove the workspace it
   was made in. The file is landed.

**Unstacking.** The branches of the held items that stay hold the deferred
commits. Take them one at a time, from the lowest up:

1. Dispatch "Unstacking an item" (`briefs.md`), and record the agent in
   `items/<key>/agent`. An item with no workspace yet has nothing to move, and
   needs no agent. If the commits cannot be separated, the user decides again,
   as an open decision of that item.
2. If its `stacked_on` names the deferred item, unset that field: it is now
   stacked on nothing. Every other item keeps it.
3. Run `approval.py withdraw <run dir> <key> 'moved off a deferred item'`, since
   the user has not seen the new branch.
4. Unset `on_hold`, unless its reason is `take-back`.
5. Act on what waited for the end of the hold: an answer or a go-ahead that the
   user gave meanwhile, or the diagnosis of a `failed` step. The branch is new,
   so an approval given before it does not count: ask for it again. Give an
   answer to a new resume agent, since `agent` names the one that unstacked.

**An item whose change has merged is never deferred.** If its `W13` or `W14`
fails, is blocked or needs the user, and the user leaves it there, set its
`next` to `null` and its status back to `landed`, and unset `needs_user` and
`open_decision`.

**Taking a deferred item back.** The user can do this at any time, also while
the deferral is still under way:

1. Append a journal entry that says so.
2. Set the item's `on_hold` to `take-back`. The tick prints it as a `held` line,
   so that an interruption does not lose the decision.
3. Finish the deferral: go on at its step 4. What the user decided about the
   dependents stands, unless they now say otherwise.
4. If the item depends on, or is stacked on, an item that stays deferred, ask
   the user, as an open decision of this item: take that one back too, or
   re-plan this one. To re-plan it, set its `depends_on`, and unstack it while
   the hold still stands. Without this the tick would call it `stuck`.
5. Give the item its status back. It must not go on past something the user has
   not answered, so take the first of these that fits:
   - `needs_user` is set, so a question or a go-ahead is still open: `paused`
     when its class is `checkpoint`, otherwise `needs-user`;
   - the user's go-ahead is due before its `next`: `paused`. It is due before
     every step at level 5, and before `W9.1` at levels 3 and 4;
   - otherwise let the item continue ("Letting an item continue").
6. Unset both fields in one write: `run_state.py unset <run dir>
   items/<key>/deferral_pr items/<key>/on_hold`. A later deferral then lands the
   text of that day.
7. Put the question or the go-ahead to the user. Give an answer to a new resume
   agent, since `agent` may name one of the deferral's. For a go-ahead with no
   question on file, see "Checkpoints" (`involvement-levels.md`).

The stacking rules see to a base that has merged since.

An item that the user agrees to and defers in the same answer is journalled as
both. Record a split-off one with `on_hold` already set to `deferral`, and go on
at step 4 of the deferral. Let one that is still to be created run its `W1`, and
`W1.1` if it has a draft ID, before you hold it.

## New work found on the way

When a step proposes an item outside its own item's scope, put it to the user,
and say where it would go in the graph. If they agree, add it as "Adding an
item" says; `/create-work-item` creates it, as its step `W1`. Unset
`items/<key>/proposals/<step>` only when the answer is in the journal and an
agreed item is recorded.
