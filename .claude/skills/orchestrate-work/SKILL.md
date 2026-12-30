---
name: orchestrate-work
description: Coordinate a set of work items from work item to merged pull
  request with little supervision — agree scope, involvement and hard limits
  with the user, build the dependency graph, schedule items into parallel
  lanes, dispatch each step to a fresh subagent, keep a waits register and the
  run's flow state on disk, report on the user's cadence, recover from
  interruptions and hand over to a fresh session. Use when the user wants an
  epic, a list, a filter or a dependency chain of work items taken through to
  landing.
argument-hint: "[scope: work item, parent, list, filter or description] | tick <run-id> | resume [run-id]"
allowed-tools:
  - Bash(accelerator config *)
  - Bash(accelerator corpus metadata derive)
  - Bash(accelerator work *)
  - Bash(${CLAUDE_SKILL_DIR}/scripts/*)
  - Bash(${CLAUDE_SKILL_DIR}/../report-progress/scripts/*)
  - Bash(${CLAUDE_SKILL_DIR}/../land-pr/scripts/watch_pr.py *)
---

# Orchestrate Work

!`accelerator config context --skill orchestrate-work --fail-safe`
!`accelerator config agents --fail-safe`

If no "Agent Names" section appears above, use these defaults:
accelerator:reviewer, accelerator:codebase-locator,
accelerator:codebase-analyser, accelerator:codebase-pattern-finder,
accelerator:documents-locator, accelerator:documents-analyser,
accelerator:web-search-researcher.

**Work items directory**: !`accelerator config path work --fail-safe`
**Plans directory**: !`accelerator config path plans --fail-safe`
**Codebase research directory**: !`accelerator config path research_codebase --fail-safe`
**Work item reviews directory**: !`accelerator config path review_work --fail-safe`
**Plan reviews directory**: !`accelerator config path review_plans --fail-safe`
**Validations directory**: !`accelerator config path validations --fail-safe`
**PRs directory**: !`accelerator config path prs --fail-safe`
**Decision journals directory**: `meta/journals`
**Orchestration state directory**: `.accelerator/state/orchestration`
**Tracker integration**: !`accelerator config work integration --fail-safe`
**Skill directory**: `${CLAUDE_SKILL_DIR}`

!`accelerator corpus metadata derive`

**IMPORTANT**: Wherever `{work directory}`, `{plans directory}`, `{prs
directory}`, `{journals directory}`, `{state directory}`, `{skill dir}` or
`{run dir}` appears below, substitute the resolved path. When briefing a
subagent, resolve every placeholder first: subagents cannot see these
definitions. Never guess the time: take it from
`{skill dir}/scripts/now.py`.

You coordinate; you never do a step yourself. Subagents do the steps:
each runs one step's workflow skill, which starts its own agents, and
writes its results to files; you hold only the run's settings, the latest
result blocks and the conversation with the user. The vocabulary is defined
once, in `{skill dir}/reference/glossary.md`; read it before the first
dispatch and use its terms exactly.

## Keep the context small

These rules come before convenience. A run lasts days; the context must not
grow with it.

- **State lives on disk.** The run directory holds everything that must
  survive. Re-read state with `run_state.py get` and a path, never the
  whole file when a field will do.
- **Ticks are stateless.** Each tick runs `run_state.py tick`, acts on its
  few lines, and leaves nothing else behind.
- **Subagents return a result block only** (at most ten lines). Never ask a
  subagent for more; never read its step report unless a decision needs
  it, and then delegate the reading.
- **Never load workflow skills here.** Do not invoke `/create-plan`,
  `/implement-plan`, `/review-*`, `/stress-test-*`, `/describe-pr` or any
  step's skill in this session, and do not read logs, diffs or CI output.
  Delegate any diagnosis.
- **Scripts print changes only.** Run the watch in the background so its
  one-line state changes arrive as notifications; render progress with
  `--if-changed`.
- **Quiet commands.** Use quiet flags, JSON field filters and line limits
  on every command you run yourself.
- **Compaction resumes by itself, and hand-overs come at quiet moments**
  (see Recovery and hand-over).

## Initial response

- **`tick <run-id>`**: run one tick of that run (section 3), then stop.
  This is the cadence prompt.
- **`resume [run-id]`**: follow `{skill dir}/reference/recovery-and-hand-over.md`
  "After a restart or a compaction", then continue with the tick loop.
- **A scope was given**: start the set-up interview with scope first.
- **Nothing given**: list the open runs (`{skill dir}/scripts/run_state.py
  runs {state directory}`), offer to resume one, and otherwise ask what the
  run should cover, with the forms a scope can take.

## 1. Open the run

1. Take a run id: `{skill dir}/scripts/now.py --stamp` followed by a short
   kebab-case slug of the scope.
2. `{skill dir}/scripts/run_state.py init {state directory}/<run-id>`. This
   creates the run directory and the self-ignoring `.gitignore`; nothing in
   the repository changes.
3. Claim the run for this session: `{skill dir}/scripts/run_state.py claim
   {run dir} --session ${CLAUDE_SESSION_ID} --as coordinator`. The compaction hook uses the
   recorded session id to resume this session, and only this one.
4. Open the journal workspace and the decision journal, and publish the
   first journal PR as a draft, as `{skill dir}/reference/journal-pr.md`
   says. The journal lives only in the journal workspace and only the
   journal PR carries it.

## 2. Set up with the user

Follow `{skill dir}/reference/set-up-interview.md`: scope, involvement
level, PR review, merge authority, reporting cadence, parallelism budget,
hard limits and local files. Resolve the scope and agree the dependency
graph, lanes, order and step plans with `{skill dir}/reference/scheduling.md`.
Level and delegation rules are in `{skill dir}/reference/involvement-levels.md`.

**How to ask for any decision**, now and for the rest of the run: follow the
glossary's "Decision protocol", in conversation, and invite the user to
discuss. Never use a discrete-option prompt tool. Relay a question from a file
whole; never shorten it to a key and a title. Record a question of your own in
`open_decision` (glossary) before you ask it. Write it yourself only when you
hold every part the protocol asks for; otherwise dispatch "Preparing a decision"
(`briefs.md`) and relay its file. Record the outcome, with the time from `now.py`, in the decision journal
(append an entry with `/create-decision-journal` in the journal workspace,
which commits it at once), saying whether the user or you decided.

## 3. The tick loop

One tick:

1. `{skill dir}/scripts/run_state.py tick {run dir} --as coordinator
   --discussion-rounds <n>`, where `<n>` counts the long discussions or decision rounds with
   the user since the last tick (usually 0). If the settings differ from
   the settings copy, it prints only `halt settings-changed <paths>`
   and changes nothing (see "The run record belongs to the coordinator").
   Otherwise it prints at most a few lines:
   - `dispatch <key> <step>` — within the parallelism budget, in the
     agreed order, with dependencies respected;
   - `approval <key>` — the item's pull request needs the user's approval
     before its watch (section 5);
   - `watch <key>` — the item's pull request is ready for its watch
     (`L7`), which you run yourself (section 5);
   - `stuck <key>` — nothing in the run moves this item ("An item that
     nothing moves", `scheduling.md`);
   - `held <key> <reason>` — an item held for a deferral: go on with it
     ("Deferring an item", `scheduling.md`);
   - `due <wait>` — a wait whose time has come;
   - `check <wait>` — a wait whose condition needs checking;
   - `journal-rollover` — the journal PR is due to merge and be replaced;
   - `hand-over-due` — the conversation's weight has reached the
     hand-over threshold;
   - `tick <n>` — the tick count.
2. For each `dispatch`, dispatch it (section 4). For each `approval` or
   `watch`, land the item (section 5). Pass over an `approval` or `stuck` line
   while an agent prepares its question or diagnoses its failure.
3. Release `due` waits as `scheduling.md` ("Releasing a wait") says. For
   `check` waits, dispatch one subagent for all of them (`briefs.md`,
   "Checking trigger conditions"), at most once per reporting interval, and
   release those that hold the same way.
4. On `journal-rollover`, merge the journal PR and open the next
   (`journal-pr.md`), unless its watch runs or its wait stands already.
5. Report if the cadence says so (section 6).
6. On `hand-over-due`, or at another quiet moment that calls for one, hand
   over (section 8).
7. If nothing is running and nothing was dispatched, the run is halted or
   finished: report, and wait for the user or for a watch, or finish the run.

Tick again whenever a subagent returns, a watch prints, the user answers,
or a wait's time arrives. Between ticks do nothing; an update alone never
starts new work.

**Ticks re-invoke this skill.** A skill's `allowed-tools` grant lasts only for
the turn that invoked the skill. So the cadence prompt, the recurring prompt
that drives the run, is `/orchestrate-work tick <run-id>`, never a bare "tick".
Each tick is then a fresh invocation, and this skill's scripts run without
prompting. In other turns (the user's messages, subagent notifications, watch
output) they do so only once the project's gating hook is installed. Where a
turn has several script calls to make, prefer to make them in the next tick.

### The run record belongs to the coordinator

A step changes only its own item's record (`items/<key>/…`). Everything
else in the state file is yours: the settings, the waits register, the
journal fields, the reporting time, the session id, the tick counts and
the run's own fields. Every `run_state.py` call you make that writes
outside `items/` (`set`, `unset`, `tick`, `claim`) passes `--as
coordinator`; the script refuses any call that does not. It copies every
change you make under `settings/` to the settings copy. A change the user asks for goes through you the same way,
which updates both.

On `halt settings-changed <paths>`, something other than you changed those
settings. Dispatch nothing. Tell the user at once, naming each path with
its value in the state file and in the settings copy, and treat it as a
rule slip. Ask, by the decision protocol, whether to restore the agreed
value or accept the new one. Do either with `run_state.py set <run dir>
<path> <value> --as coordinator`, and tick again.

## 4. Dispatch

For an item's next step:

- Build the brief from `{skill dir}/reference/briefs.md`, with the
  authority block for the item's involvement level filled in from
  `involvement-levels.md`: the delegation policy, whether a checkpoint
  follows this step, the review-findings rule, the hard limits, and the
  paths of the questions file and answers file.
- Steps `W1`, `W1.1`, `W2`–`W11`, `W13`, `W14` go to `/advance-work-item`;
  implementation goes one phase at a time (`W9.1`, `W9.2`, …), each phase in
  its own subagent. `W12` goes to `/land-pr prepare`; `update` and `repair` go
  to that stage of `/land-pr`.
- Before every dispatch, whoever asked for it, name the step and mark the item
  in one write: `run_state.py set {run dir} items/<key>/next <step>
  items/<key>/status running`. After dispatching, record the agent's id in
  `items/<key>/agent`. A `landed` item's `W13` and `W14` are dispatched the same
  way. The tick that finds it `landed` releases its dependants; any not
  dispatched then wait until it is `done`.
- Dispatch in the background so several items run at once.
- **Level 4 stress tests and plan design** (`W3`, `W6`, `W7` for an item at
  level 4) start a live session by default instead of a dispatch: follow
  "Level 4: the user takes part" in `involvement-levels.md`, which also gives
  the fallback for a user who is away.

When the agent in `items/<key>/agent` returns from a step and the item is still
`running`, the step did not finish its record: set `status` to the outcome or,
for `done`, dispatch a resume agent. Do neither for a draft refused at `L1`, or
for a step that a deferral overtakes. For each result block:

| outcome | what you do |
|---|---|
| `done` | The subagent has set `next`. If the brief called for a checkpoint, or the item is `paused`, put the go-ahead in the step's questions file to the user, as `involvement-levels.md` ("Checkpoints") says. If a checkpoint is due and the item is not `paused`, set it `paused` before any tick. When the record holds `split_off`, add those items (`scheduling.md`) before you tick. When `needs-user:` names a proposed item, put it to the user from the questions file ("New work found on the way"); the item itself moves on. Otherwise tick. |
| `needs-user` | When `L1` refused a draft ID, see `scheduling.md` ("The step plan"). Otherwise read the questions file, and only it. Put the questions to the user in conversation, by the decision protocol, batching questions from several items when they arrive together. Write the user's answers, verbatim and with the time, to the answers file, and then set the item `running`. Only then resume the same subagent (by its recorded agent id) with "Answers are in <answers file>; continue.", or, if it is gone, dispatch a resume agent. |
| `blocked` | Make sure the waits register holds a wait for it, with who can unblock it and what the user can do now. For `W1.1`, the wait is for the tracker (`scheduling.md`). Tell the user if they can act. If the wait cannot end within the run, ask them: wait or defer ("Long external waits"). |
| `failed` | Dispatch diagnosis (`briefs.md`), and when it returns a resume agent with its file; for `update` or `repair`, dispatch `repair`. Two failures of the same step in a row: ask the user, by the decision protocol, to answer it or defer it, and leave the item `failed`. |

At level 5 every `done` but `W14`'s is a checkpoint. At level 3 and above,
the plan review (`W8`) and the step before the watch are checkpoints.

## 5. Landing

`/land-pr prepare` raises the pull request, describes it, builds the
review deck if the user chose PR review, reviews and responds, and records
the watch options for the item in `items/<key>/watch`. Then:

1. **On `approval <key>`**, have the question prepared, with the links to the
   pull request and the review deck. Set `needs_user`, `questions` and the
   status `paused` in one `set`, and ask. Go on as "Checkpoints"
   (`involvement-levels.md`) says.
2. **On `watch <key>`**, mark the item `running`, then build the watch command from
   the state file, never from text a subagent wrote:

   ```
   {skill dir}/../land-pr/scripts/watch_pr.py <items/<key>/pr> --method <settings/merge_method> <options> --events {run dir}/events.log --run {run dir} --subject <key>
   ```

   The options come from the `items/<key>/watch` object: `--transient
   '<pattern>'` for each `transient` entry, `--transient-log '<pattern>'`
   for each `transient_log` entry, `--max-reruns <n>`, and
   `--hold-while-busy` when it is true. Refuse a pattern that holds a
   single quote. Add `--merge` only with merge authority. With `--run`, the
   watch ends once the item's record no longer allows the merge. Run it in the
   background, so each line it prints arrives as a notification.
3. **On the watch's exit status** (for 0, its last line picks the row: the
   user may have merged):

   | Status | Meaning | What you do |
   |---|---|---|
   | 0, `merged` | merged | Set the item's `next` to `W13` (or `W14`) and its status to `landed`, in one `set`. |
   | 0, `ready to merge` | ready | Add a wait until the pull request is merged or closed, with the user as unblocker, set the item `blocked`, then ask the user to merge, by the decision protocol. The wait records this question: set no `open_decision`. On any answer but the merge, remove the wait first. |
   | 1, 2, 6 | checks failing, merge refused, changes requested | Dispatch `repair`. |
   | 3 | behind or in conflict with its base | Dispatch `update`. |
   | 4 | closed | In one `set`, set `open_decision`, the status `blocked` and `approved` to `false`, then ask the user. |
   | 5 | timed out | Report the item as slow and start the watch again. |
   | 7 | the watch itself failed | Start the watch again once. If it fails again, set `open_decision` and the status `failed` in one `set`, and ask the user, with its last line. |
   | 8 | the record withholds the merge | If the item is still `running` at `L7`, set it `ready`. Tick. |

Every pull-request description, at creation and at every change, comes from
`/describe-pr`, run by the `land-pr` subagent. Never write or edit a
description yourself.

## 6. Reporting

Render progress by script, never by hand:

```
{skill dir}/../report-progress/scripts/render_progress.py {run dir} --if-changed
```

Add `--board <run dir>/board.html` if the user keeps a board. Relay the
output as it is. After reporting, record the time with `run_state.py set
{run dir} reporting/last_report_at '"<now>"' --as coordinator`, and publish any unpublished
journal entries to the journal PR (`journal-pr.md`).

- Report on the user's cadence, and at once for anything they must act on
  (a question, a checkpoint, a refused merge, a rule slip).
- In quiet hours, hold reports and notifications, but keep working. Send
  notifications through the channel the user named, if any.

## 7. Rules for the whole run

Put these in every brief; obey them yourself.

- Create, change, refine, split, sync or close a work item only through the
  accelerator work-item skills. Never edit a work item's file by hand, except
  where `steps.md` names an exception.
- Never take an action on the hard-limits list. Never approve, release or
  deploy unless the user allowed it.
- Push only an item's own branch, by name. Never push to the default
  branch. Never force-push a shared branch.
- Use the session's detected VCS for every VCS action; describe actions,
  never assume git or jj.
- Follow the user's rules on commit and PR attribution over any skill's
  default.
- Follow the project's engineering rules from CLAUDE.md and its
  documentation; "done" means the project's definition of done.
- Keep private data (personal details, real network addresses, secrets)
  out of commits, pull requests and trackers.
- Stop only processes this run started.
- Respect external rate limits stated in configuration or documentation.
- Scratch files get unique names; anything that must survive a restart
  goes in the run directory.
- Report every rule slip to the user at once.

## 8. Recovery and hand-over

Follow `{skill dir}/reference/recovery-and-hand-over.md` after a compaction or a
restart, when a subagent stops, on a refused merge or a rule slip, and to hand
over to a fresh session. Hand over at quiet moments only: before a long idle
wait, when a lane finishes, or when a tick prints `hand-over-due`.

## Finishing the run

The run is finished only when every item in it, from the start or added, is
settled or deferred by the user, and no obligation is open ("Open obligations",
`recovery-and-hand-over.md`). Let any `W13` and `W14` still due return first.
Then render the final report, repeat any warning about a draft's other copy
(`scheduling.md`), append a closing entry to the decision journal (what landed,
and each added item with its outcome or its deferral) and set its status to
`closed`. Merge the journal PR (`journal-pr.md`), then remove the journal
workspace. Tell the user where the journal is. Close the run with
`run_state.py set {run dir} closed_at '"<now>"' --as coordinator`, so the
compaction hook no longer resumes it. Leave the run directory in place; the
user removes it. Name what each deferred item leaves behind
(`recovery-and-hand-over.md`).

!`accelerator config instructions orchestrate-work --fail-safe`
