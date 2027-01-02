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

If the old session is still open, hand over there first ("Hand-over"), or have
the user close it: a run has one session at a time. Then read only these, in
this order:

1. `run_state.py runs .accelerator/state/orchestration` to find the run,
   if the user did not name it.
2. The latest hand-over file in the run directory, if one exists. Its list of
   added items says what this session must still finish.
3. The tail of the decision journal (its last five entries).
4. `run_state.py get <run dir> settings`, `run_state.py get <run dir>
   journal` and `render_progress.py <run dir>`.
5. In a fresh session, claim the run: `run_state.py claim <run dir> --session
   ${CLAUDE_SESSION_ID} --as coordinator`. This also resets the hand-over
   weight.

Do not re-read step reports, logs or the conversation. After a restart or a
hand-over, every subagent and watch of the old session has ended. After a
compaction they may still be live: find those by the agent ids in
`items/<key>/agent` and the background tasks the session still lists. Then,
before the first tick:

1. **In a run opened under an earlier version of these skills**, once: set
   `work_item` to the record key on every record that has none, unless its key
   is run-local; move a question of your own from `needs_user` to
   `open_decision`; and set `next` to `repair` on an item that is `failed` at
   `L7`. Stop each watch that still runs: end the watches that run from an older
   checkout before you use these scripts. An older watch keeps the rules it
   started with, and it does not see the lock of the new scripts. Do not name
   its item as `--live` below. An `approved: true` names
   no commit and is no approval: the next tick replaces it and asks the user
   once more. A question for an approval that has no `Commit:` line is void,
   with any answer to it: have it prepared and ask again. Give each wait for the
   user's merge of an item's own pull request `"kind": "user-merge"`, so that a
   landing starts its watch again, and, when the user has been asked, the time as
   its `asked_at`.
2. Settle what only the journal holds ("Open obligations", below).
3. Run `run_state.py recover <run dir> --as coordinator`, with `--live <key>`
   for each item whose agent or watch still runs, so that no item has two agents
   and no pull request two watches. It puts the records right where that needs
   no judgement. An interrupted watch goes back to `ready`, so the tick checks
   the approval before it is watched again. Then it prints what is left to do:
   - **`resume <key> <step>`**: the step's agent is lost. Set the item `running`
     and dispatch a resume agent (`briefs.md`). For `repair`, the watch's last
     line is in the events log.
   - **`ask <key>`**, or `ask run`: a question may still be open. Look for the
     answer in the answers file and the journal first. An answer counts only
     when it is newer than the question's `Asked:` line. In the answers file it
     also names the same round; in the journal it is about the same decision.
     Then act on it as if the user had just given it. Otherwise put the question
     to the user again, or have one prepared when there is none on file. For the
     approval of a pull request, run `{skill dir}/scripts/approval.py status
     {run dir} <key>`. When it prints `approved` and the question's own commit,
     the answer is recorded: let the item continue. Otherwise ask for it again.
     Never take the approval of a pull request from the journal or a file.
     An open decision that gives its time is answered only by a newer entry. For a
     wait for the user's merge without an `asked_at`, ask the user to merge
     and set it.
     When the same item also has a `resume` line, settle the question first, and
     dispatch one agent.
   - **`recheck <key>`**: the item is `blocked` and no wait holds it. Add its
     wait again if what it waited for still holds it. At `W1.1` that is the
     tracker: another wait of the item does not count. Otherwise let the item
     continue, as `scheduling.md` says.
   - **`live-session <key>`**: read the result file if the session has written
     it. Otherwise leave the item to the user.
   - **`split-off <key>`**: record the items in that folder, and unset the
     field, as "Adding an item" (`scheduling.md`) says. A follow-up's wait goes
     into the register first, if it is not there.
   - **`proposals <key>`**: put each to the user again, unless the journal
     already holds the answer.

   One exception to `resume` and `ask`: an item held for its deferral, at a `W2`
   whose split the user has not agreed to, is set `ready` instead.

Restart the watch of the journal PR too, if one was merging and no longer runs.
Check the journal workspace through the session's VCS: entries committed but not
on the journal PR are published at the next report.

## Open obligations

After a restart, a compaction or a hand-over, and again before the run is
closed, compare the journal's entries since the last hand-over with the records
(`run_state.py get <run dir> items`), settled items included. The latest
*decision* about an item counts, not an entry that only says what has happened.

- Record an agreed item that has no record, except a split-off item whose parent
  is still at `W2`: it is recorded when that step returns.
- For an item deferred there, and here still open or on hold for `take-back`,
  start at step 3 of "Deferring an item" (`scheduling.md`), once the item has
  been created. A settled item is never deferred.
- For an item taken back there and here still `deferred`, or on hold for
  `deferral`, start at step 2 of "Taking a deferred item back".

Then settle what the records hold: each line that `recover` prints, as above,
and each `held` line of the tick. A run is closed only when neither prints one.

**What a deferred item leaves behind.** Its file is on the default branch. Its
unfinished work is only in its workspace and in any open pull request of its
own: name both to the user when the run closes.

## When a subagent stops

A subagent that ends without a result block (network, limits, crash) has left
its step in an unknown state. When the item is still `running` and
`items/<key>/agent` names that subagent, append an event with the reason and
dispatch a resume agent. Never assume the step finished. When its status has
changed, the step had written its result: go by the record, as for a result
block, and never set the item `running` again.

## Refused merges and rule slips

- A refused merge is a failure, never a success: the item stays at `repair`
  until that stage explains and fixes it.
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

1. Start no further step. Wait for each subagent to return, or stop it, and stop
   each watch. Leave the item of a stopped one `running`: `recover` sees to it.
2. Write `<run dir>/hand-over-<filename stamp>.md` from
   `{skill dir}/templates/hand-over.md`. Fill "Items added during the run" from
   the `added:` line of the report and the deferrals in the journal.
3. Record the hand-over in the events log and the decision journal, then
   merge the journal PR (`journal-pr.md`), so the next session starts
   from a journal on the default branch.
4. Check that no subagent or watch of this session still runs. Then tell the
   user, in two lines, that a fresh session continues the run with
   `/orchestrate-work resume <run-id>`, and stop.
