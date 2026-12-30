# Recovery and hand-over

Terms are defined in `glossary.md`.

## After a compaction: automatic

A compaction is an automatic hand-over to the same session. The project's
compaction hook (`{skill dir}/scripts/compact_hook.py`, installed at
set-up; see `set-up-interview.md`) runs on the `SessionStart` event with
matcher `compact`, from a cwd inside the project, with the mise shims on
`PATH`. It stays silent unless this session's id is the run's
recorded `coordinator_session_id`, or, for a run that recorded none, the
run's id appears in this session's transcript. When it matches, it tells
the session the run id and run directory and to continue with
`/orchestrate-work resume <run-id>`. Do that at once, with no question to
the user, following the steps below. If the hook is not installed, the
user starts the resumption with the same command.

## After a restart, a compaction or a hand-over

Read only these, in this order:

1. `run_state.py runs .accelerator/state/orchestration` to find the run,
   if the user did not name it.
2. The latest hand-over file in the run directory, if one exists. Its list of
   added items says what this session must still finish.
3. The tail of the decision journal (its last five entries).
4. `run_state.py get <run dir> settings`, `run_state.py get <run dir>
   journal` and `render_progress.py <run dir>`.
5. In a fresh session, claim the run: `run_state.py claim <run dir>
   --session ${CLAUDE_SESSION_ID} --as coordinator`. This also resets the hand-over weight.

Do not re-read step reports, logs or the conversation. After a restart or
a hand-over, every subagent and watch of the old session is gone. First settle
the "Open obligations" (below), before you resume an agent, restart a watch or
tick. Then, still before the first tick, go by the status and `next` of each
item that is not on hold; the first rule that fits applies:

- **`running` at `W13` or `W14`**: it has merged. Set it back to `landed`
  and tick.
- **`landed`, with `next` a step before landing**: set `next` to `W13`, or
  to `W14` without a tracker.
- **`running` past `W1.1`, with a wait for it in the register**: set it
  `blocked`, and start no agent or watch. Either its `W1.1` was interrupted
  after it set `next`, or it waits at `L7` for the user's merge.
- **`blocked`, with no wait in the register**: add its wait again if what it
  waited for still holds it. Otherwise let it continue, as `scheduling.md`
  says.
- **`running` at `L7`**: restart its watch. When its `stacked_on` names a
  merged base, dispatch `/land-pr update` instead.
- **any other `running` item**: dispatch a resume agent (see `briefs.md`).

Restart the watch of the journal PR too, if one was merging. After a
compaction the session's background subagents and watches may still be
live: apply the rules for `running` items only to those whose task has
ended, by the agent ids in `items/<key>/agent` and the background tasks the
session still lists, so that no item has two agents and no pull request
two watches. Check the journal workspace through the
session's VCS: entries committed but not on the journal PR are published
at the next report.

## Open obligations

After a restart, a compaction or a hand-over, and again before the run is
closed, read `run_state.py get <run dir> items` once, settled items included.

First compare the journal's entries since the last hand-over with the records.
The latest entry about an item counts.

- Record an agreed item that has no record, except a split-off item whose parent
  is still at `W2`: it is recorded when that step returns.
- For an item deferred there and still open here, start at step 3 of "Deferring
  an item" (`scheduling.md`), once the item has been created. A settled item is
  never deferred.

Then settle what the records hold:

- **`split_off`**: record the items in that folder, and unset the field, as
  "Adding an item" (`scheduling.md`) says. A follow-up's wait goes into the
  register first, if it is not there. While the parent is still `running` at
  `W2`, leave this until that step returns.
- **`proposals`**: put each to the user again, unless the journal already holds
  the answer.
- **`on_hold`**: go on with the deferral or the unstacking at step 4 of
  "Deferring an item". If `needs_user` holds a question of your own, put it to
  the user again first. Never restart the watch of a held item's own pull
  request: set an item that was `running` at `L7` `ready` instead. When the item
  has a `deferral_pr`, check that pull request, and watch it again if it is
  still open; never raise a second one. When a held item is `running` and its
  agent is gone, an item to defer needs no new agent: its step counts as
  returned, unless it is `W1` or `W1.1`, which gets a resume agent, as the file
  cannot land without it. An item to unstack gets its resume agent now, and is
  unstacked when that returns.
- **`needs_user`** on an item that is neither `needs-user`, `paused` nor
  deferred: the question was not answered. Ask it.

**What a deferred item leaves behind.** Its file is on the default branch. Its
unfinished work is only in its workspace and in any open pull request of its
own: name both to the user when the run closes.

## When a subagent stops

A subagent that ends without a result block (network, limits, crash) has
left its step in an unknown state. Mark the item `failed` with the reason,
then dispatch a resume agent. Never assume the step finished.

## Refused merges and rule slips

- A refused merge is a failure, never a success: the item stays at `L7`,
  status `failed`, until `/land-pr repair` explains and fixes it.
- Report every rule slip to the user at once, whoever made it: what
  happened, what it touched, and what you propose to undo it. Record it in
  the decision journal. Do not continue the affected item until the user
  has seen it.

## Hand-over

Hand over deliberately to a fresh session only at a quiet moment:

- before a long idle wait (every item waits on the user, a wait or a
  watch, and none is expected to move soon);
- when a lane finishes;
- when a tick prints `hand-over-due`.

`hand-over-due` comes from the **hand-over weight**: each tick adds 1, and
each long discussion or decision round with the user adds
`settings/handover/discussion_weight` (default 5), passed to the tick as
`--discussion-rounds`. A round is one exchange in which the user and you
work through questions, a checkpoint or a decision, beyond a one-line
reply. The tick prints `hand-over-due` once the weight reaches
`settings/handover/ticks` (default 40). Claiming the run in the new
session resets the weight.

1. Wait for the subagents running now to return, or note their agent ids.
2. Write `<run dir>/hand-over-<filename stamp>.md` from
   `{skill dir}/templates/hand-over.md`. Fill "Items added during the run" from
   the `added:` line of the report and the deferrals in the journal.
3. Record the hand-over in the events log and the decision journal, then
   merge the journal PR (`journal-pr.md`), so the next session starts
   from a journal on the default branch.
4. Tell the user, in two lines, that a fresh session continues the run
   with `/orchestrate-work resume <run-id>`, and stop. Do not start new
   work after writing the hand-over.
