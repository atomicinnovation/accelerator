# Recovery and hand-over

Terms are defined in `glossary.md`.

## After a restart or a compaction

Read only these, in this order:

1. `run_state.py runs .accelerator/state/orchestration` to find the run,
   if the user did not name it.
2. The latest hand-over file in the run directory, if one exists.
3. The tail of the decision journal (its last five entries).
4. `run_state.py get <run dir> settings`, `run_state.py get <run dir>
   journal` and `render_progress.py <run dir>`.

Do not re-read step reports, logs or the conversation. Items whose status
is `running` may have lost their subagent: dispatch a resume agent for each
(see `briefs.md`), and restart the watch of every item at `L7` and of the
journal PR if one was merging. Check the journal workspace through the
session's VCS: entries committed but not on the journal PR are published
at the next report.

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

Hand over when the conversation has grown past what a fresh session would
need: after `settings/handover/ticks` ticks (default 40) or when the session's
context is roughly two-thirds used, whichever comes first, and always
before a long idle wait.

1. Wait for the subagents running now to return, or note their agent ids.
2. Write `<run dir>/hand-over-<filename stamp>.md` from
   `{skill dir}/templates/hand-over.md`.
3. Record the hand-over in the events log and the decision journal, then
   merge the journal PR (`journal-pr.md`), so the next session starts
   from a journal on the default branch.
4. Tell the user, in two lines, that a fresh session continues the run
   with `/orchestrate-work resume <run-id>`, and stop. Do not start new
   work after writing the hand-over.
