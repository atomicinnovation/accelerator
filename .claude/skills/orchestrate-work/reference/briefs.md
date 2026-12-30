# Briefs for dispatched subagents

Terms are defined in `glossary.md`. A brief is all a subagent knows:
resolve every path to an absolute one and every placeholder to its value
before sending. Keep briefs short: the skill the subagent loads carries the
method; the brief carries only this run's facts.

Every step brief (a work-item step, a live session, landing a pull
request) carries this line:

```
Run state: write only items/<key>/… with run_state.py, and append to the
events log. Never change settings/ or any other part of the state file.
```

Every brief ends with:

```
End with the result block and nothing else:
item: <key>   step: <step>   outcome: done | blocked | needs-user | failed
wrote: <paths>
pr: <n or none>   checks: <passing | failing: names | pending | none>
needs-user: <one sentence or none>
next: <the next step or none>
Put every detail, log, diff and finding in files under the run directory.
```

## A work-item step

```
Run /advance-work-item for one step.

Run directory: <abs path>
Item: <key>   Work item: <work_item, or "not created yet">
Step: <step>   Item workspace: <abs path or "create it">
Item file: <path, only when it is not on the default branch>
Step that follows: <only when it is not the next one in the step plan>
Default branch: <name>
<the authority block from involvement-levels.md, filled in>
Commit and PR attribution: <the user's rule>
Local files to copy into a new item workspace: <paths and modes>
```

## A live session

Written to `<run dir>/items/<key>/live/<step>-brief.md`; the command starts
an agent session in the item workspace with `/advance-work-item live
<brief path>`.

```
Run /advance-work-item for one step, in live mode: the user is here.

Run directory: <abs path>
Item: <key>   Work item: <work_item, or "not created yet">
Step: <step>   Item workspace: <abs path>
Skill: <the step's skill>
Documents: <the item's work item, research, plan paths>
<the authority block, filled in>
Step report: <run dir>/items/<key>/steps/<step>.md
Result file: <run dir>/items/<key>/steps/<step>-result.md
Commit and PR attribution: <the user's rule>
```

## Landing a pull request

```
Run /land-pr <stage> for one item.

Run directory: <abs path>
Item: <key>   Work item: <work_item, or "not created yet">
Stage: prepare | update | repair
Item workspace: <abs path>   Base branch: <name>
PR review chosen: <yes | no>   Merge authority: <yes | no>
Watch result (repair only): <the watch's last line and exit status>
<the authority block, filled in>
Commit and PR attribution: <the user's rule>
```

## Publishing the journal

```
Publish the run's decision journal. Change nothing in the journal itself.

Journal workspace: <abs path>   Branch: <name>   Default branch: <name>
Journal PR: <n or none>   Ready for review: <yes | no>
Run directory: <abs path>
Commit and PR attribution: <the user's rule>

1. Push the branch by name.
2. If there is no journal PR, open one as a draft with the host's CLI,
   based on the default branch, titled "Decision journal: <run id>", with a
   placeholder body.
3. Ready for review: yes → mark the draft ready.
4. Run /describe-pr <n> for its description; never write it by hand.
5. Do not change the state file. Return the journal PR's number; the
   coordinator records it.
```

## Resolving a large scope

```
Resolve this scope to work items and write <run dir>/scope.md: one line per
item with id, whether that is a draft ID (it starts "draft-"), title, status,
kind, dependencies (blocked_by, blocks and links in the body), and whether a
dependency outside the list is not done.
Scope: <the user's words>
Work items directory: <abs path>
Use accelerator work list / show; do not change any item.
```

## Checking trigger conditions

One subagent checks every `check` wait of a tick:

```
For each wait below, decide whether its trigger condition holds now, from
the evidence named. Write your evidence to <run dir>/waits/<tick>.md.
Change nothing.
<wait id>: <condition>
Return one line per wait: "<wait id>: holds | not yet | cannot tell: why".
```

## Diagnosis

When a step fails or a watch ends badly, the coordinator does not read the
logs. It dispatches `/land-pr repair` for check failures and refused
merges, and for any other failure:

```
Diagnose why <step> failed for item <key>, work item <work_item, or "not
created yet">. The step report is <path>; the item workspace is <path>.
Write the diagnosis to <run dir>/items/<key>/steps/<step>-diagnosis.md: what
failed, the evidence, the cause, and the smallest fix. Do not fix anything.
```

## Resuming after an interruption

```
You resume an interrupted step. Before acting, inspect: the item's record
(run_state.py get <run dir> items/<key>), its step reports, its questions
and answers files, and the item workspace's state through the session's
VCS. Decide whether the step finished, partly finished or never started,
and say which in the step report. Then continue it as the brief below says.
<the original brief>
```
