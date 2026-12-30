# Hand-over: {run id}

Written: {UTC time from now.py}
Decision journal: {path}
Ticks so far: {n}

## Where the run stands

{The output of render_progress.py, pasted as is.}

## In flight

{One line per item whose subagent or watch was stopped for this hand-over: item,
step, how far it got. "None" if every one had ended by itself.}

## Waiting on the user

{One line per open question, checkpoint or approval: item, what is asked,
the questions file.}

## Items added during the run

{One line per item: work-item ID, record key, status, and any deferral with its
reason. "None" if the run added none.}

The session that takes over this run must finish every added item that is not
settled or deferred.

## Agreed but not yet recorded in state

{Anything the user agreed in conversation that the state file does not yet
carry. "None" when the state file is complete, which it should be.}

## Next actions

{The next two or three things the new coordinator should do, in order.}
