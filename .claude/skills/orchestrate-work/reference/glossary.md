# Glossary of unattended runs

One vocabulary for `orchestrate-work`, `advance-work-item`, `land-pr`,
`report-progress` and `create-decision-journal`, and for any core skill that
learns to run unattended. Each term is defined once, here. Use the term as
written; do not coin a synonym.

## The run

- **Run** — one orchestration of a set of work items, from the set-up
  interview until it is **finished** (see flow state). It has a **run id**:
  `<filename stamp>-<slug>`, for example `2026-03-04_05-06-07-sign-in`.
- **Coordinator** — the main session running `orchestrate-work`. The only
  long-lived context in a run. It schedules, dispatches, asks the user and
  reports; it never does a step itself.
- **Run directory** — `.accelerator/state/orchestration/<run-id>/`, the
  run's durable memory. Untracked: `.accelerator/state/orchestration/
  .gitignore` contains `*`. Holds the state file, the events log, step
  reports, questions files and answers files.
- **State file** — `state.json` in the run directory: the settings, every
  item's record and the waits register. Changed only through
  `run_state.py`, one value at a time. Everything outside `items/` (the
  settings, the waits register, the journal fields, the session id, the
  tick counts) belongs to the coordinator, which names itself with `--as
  coordinator`; a step subagent writes only its own item's record and the
  events log.
- **Settings copy** — `settings.lock.json` in the run directory: the
  settings as the coordinator last wrote them, kept outside the state
  file. A tick whose settings differ from the copy halts the run.
- **Events log** — `events.log` in the run directory: one line per change,
  `<UTC time> TAB <subject> TAB <text>`, where the subject is a record key
  or `run`. Scripts and agents append; nothing rewrites it.
- **Decision journal** — a document of type `journal` and kind `decision`
  in `meta/journals/`, one per run, holding every decision with its
  options, who decided and why. Distinct from an ADR.
- **Journal workspace** — an isolated workspace from the latest default
  branch, kept by the coordinator for the decision journal alone. Never an
  item workspace.
- **Journal PR** — the one pull request per run that carries the decision
  journal. Opened as a draft, pushed at each report, merged when the run
  finishes, at a hand-over, and at each **journal rollover** (by default,
  daily once a run is two days old), after which a fresh one continues the
  same file. Only the journal PR touches the journal. It merges under the
  same merge authority and required checks as any other pull request.
- **Coordinator session id** — the session id the coordinator records in
  the state file (`coordinator_session_id`) when it claims a run, at the
  start and after each hand-over.
- **Compaction hook** — the project hook on `SessionStart` with matcher
  `compact` that tells the coordinating session, and no other, to resume
  its run after a compaction.
- **Hand-over weight** — the measure of conversation that decides when a
  hand-over is due: 1 per tick, plus a configured weight (default 5) for
  each long discussion or decision round with the user.
- **Hand-over** — a file the coordinator writes to the run directory before
  a fresh coordinator session takes over, so the run continues without the
  old conversation. It passes on the obligation to finish every added item,
  and does not end it. Deliberate hand-overs happen only at quiet moments; a
  compaction is an automatic hand-over to the same session.

## Settings agreed with the user

- **Scope** — the work items a run covers, resolved to a concrete list. The
  list grows with each added item: the records under `items/` are the current
  list, and `settings/scope` keeps what the user first agreed.
- **Involvement level** — how much the user decides, from 1 (hands-off) to
  5 (paired). Set for the run and overridable per item. Defined in
  `involvement-levels.md`.
- **Hard limits** — actions no agent in the run may take, gathered from
  CLAUDE.md, configuration and the user.
- **Merge authority** — whether the coordinator may merge a pull request
  once its checks pass and any required approval is given.
- **PR review** — whether the user reviews each pull request before merge,
  through a review deck.
- **Review deck** — the page `/explore-pr` builds for a pull request.
- **Parallelism budget** — how many items may have a step running at once,
  with any token or CI budget the user sets.
- **Reporting cadence** — when the coordinator reports, its quiet hours,
  time zone and notification channel.

## Work

- **Item** — one work item in the scope, there from the start or added. Its
  record in the state file is kept under its record key, and has a **run item
  status** and a **next step**.
- **Added item** — an item the run added with the user's agreement: created
  when the scope was resolved, split off at `W2`, or found on the way. Its
  record holds `added: true`.
- **Work-item skills** — the accelerator skills that create or change a work
  item, such as `/create-work-item`, `/refine-work-item`, `/update-work-item`
  and `/sync-work-items`. Every change to a work item in a run goes through one
  of them, wherever its file is. To copy or move the file unchanged is not an
  edit.
- **Draft ID** — a work-item ID that starts `draft-`, provisional until the
  tracker confirms the item. It exists only when `work.id_pattern` is
  `{tracker}` and a tracker integration is configured. The item's `status`
  field says nothing about it.
- **Record key** — the name of an item's record in the state file, written
  `<key>` in paths. It never changes and is never a draft ID. An existing item
  that joins with a confirmed ID uses that ID. An item with a draft ID, and
  every item the run creates or splits off, gets the next free **run-local
  key**: `new-1`, `new-2` and so on. Dependencies, `stacked_on`, waits, events,
  the result block's `item:` and the run directory's paths all use the record
  key.
- **`work_item`** — the attribute `items/<key>/work_item`: the item's current
  work-item ID. Briefs, branches, pull request titles, documents and reports
  name the item by it. A record without one is an item that is not created yet.
- **`after_sync`** — the attribute `items/<key>/after_sync`: the step that
  follows a `W1.1` run out of its place in the step plan. The coordinator sets
  it before it sends the item back, and `W1.1` unsets it once `next` holds that
  step.
- **Draft sync** — `W1.1`: a targeted `/sync-work-items` push of one item with
  a draft ID, so that it takes its tracker key.
- **Step** — one row of the work-item pipeline (`W1` to `W14`, with `W1.1` for
  a draft sync and `W9.<phase>` for each implementation phase) or of landing
  (`L1` to `L7`: raise, describe, review deck, review, respond, record the
  watch options, and the watch). Exactly one step runs per subagent; `L7` runs
  in the coordinator. An item's **next step** can also be a **landing stage**,
  `update` or `repair`, which brings a raised pull request back to `L7`. While
  one runs or is due, `next` names it, so that nothing watches the pull request.
- **Step plan** — the steps an item will run, decided at scheduling: which
  optional steps (refine, stress tests) it takes and why.
- **Run item status** — where an item stands in the run, kept in its record
  in the state file and changed only through `run_state.py`. The **work-item
  status**, the `status` field in the work item's frontmatter, is a separate
  record. The run item status is one of:
  - `ready` — its next step may be dispatched;
  - `running` — a subagent is on its next step, or its watch runs;
  - `needs-user` — a question of its step waits for the user;
  - `paused` — a checkpoint waits for the user's go-ahead;
  - `blocked` — something outside the run holds it (see waits register);
  - `failed` — its last step failed and needs diagnosis;
  - `landed` — its pull request merged;
  - `done` — landed, synced and cleaned up;
  - `deferred` — the user left it to a future run: it is not dispatched,
    releases no dependents and is closed for this run.
- **Settled** — an item that is `landed` or `done`. A settled item releases
  the items that depend on it.
- **Closed for this run** — an item that is settled or deferred.
- **Deferral** — the user's explicit decision, recorded in the decision
  journal, to leave an item to a future run. Never the coordinator's own. The
  item's file is on the default branch before the item is `deferred`. See
  "Deferring an item" in `scheduling.md`. The user can **take the item back**
  while the run is open.
- **Deferral PR** — the pull request that brings a deferred item's file to the
  default branch, and nothing else. Its number is held as
  `items/<key>/deferral_pr`, never as `pr`, which is the item's own pull
  request.
- **On hold** — an item whose record holds a reason in `items/<key>/on_hold`:
  `deferral` while the coordinator defers it, `take-back` while it gives a
  deferred item back to the run, or `unstacking` while an item it is stacked on
  is deferred. The tick neither dispatches nor watches a held item, whatever its
  status, so a step that returns meanwhile cannot set it going again. It prints
  `held <key> <reason>` instead. No agent is started on a held item except by
  the deferral itself, or to finish a step that an interruption stopped. An
  answer to one of its questions is written to the answers file, and acted on
  when the hold ends, or at once when a step the deferral needs
  (`scheduling.md`) waits for it.
- **Open decision** — a question of the coordinator's own that waits for the
  user: about an item in `items/<key>/open_decision`, about the run in the state
  file's own `open_decision`. It holds one sentence, and the path of the
  question's file when there is one. The coordinator sets it before it asks, and
  unsets it only when the answer is in the journal and acted on. While an item
  has one, its pull request is not merged. The request to merge a pull request
  is no open decision: the wait for that merge records it, and ends with it. A
  second question is added to the text, never put in its place. A question that
  a step raised, or that ends a checkpoint, is held in `needs_user` and
  `questions` instead, and no step writes an open decision.
- **Open obligation** — something the user agreed or was asked that is not
  finished yet, and keeps the run open. Four fields hold one: `split_off` (items
  split off an item that have no record yet), `proposals` (proposed items the
  user has not decided on), `on_hold` and `open_decision`. A run whose items are
  all closed is not closed itself while one is open.
- **Item workspace** — the isolated working copy (worktree or VCS
  workspace) an item works in, made from the latest default branch. It is
  named after the record key, with the run id in front when the key is
  run-local (`<run-id>-new-1`), because `new-1` exists in every run.
- **Step report** — the full output of one step, at `<run directory>/
  items/<key>/steps/<step>.md`. Everything that does not fit in the result
  block goes here.
- **Dependency graph** — which items must land before which, from each
  item's `blocked_by`, `blocks` and links.
- **Lane** — a chain of items that runs in sequence; lanes run in
  parallel within the parallelism budget.
- **Stacked item** — an item whose branch builds on another item's branch
  before that one merges; its pull request targets the lower branch.
- **Merged base** — the item that a stacked item's `stacked_on` names, once it
  has merged: when it is settled, or when its next step is `W13` or `W14`,
  whatever its status. The tick prints `dispatch <key> update` for a stacked
  item at `L7` whose base has merged.

## Delegation

- **Question class** — the kind of decision a question asks for:
  `evidence`, `hard-limit`, `scope`, `quality-bar`, `contested-finding`,
  `new-pattern`, `design-change`, `criterion-reading`, `record-change`,
  `convention-change`, `design-choice`, `stress-test`,
  `implementation-choice`. Each is
  defined in `involvement-levels.md`.
- **Review-findings rule** — the line of the authority block that says
  which verified review findings the subagent fixes and which it passes
  back. Findings are classified by the effect of their fix: a fix that
  needs no pass-back class is made, the rest are passed back.
- **Contested finding** — a review finding the subagent would decline but
  cannot show to be wrong. Distinct from a finding shown wrong, which is
  never fixed and needs no one's decision.
- **Delegation policy** — for one dispatched step: the question classes the
  subagent may decide itself, from evidence, and the classes it must pass
  back. Built from the involvement level. Empty at level 5.
- **Authority block** — the part of every brief that carries the item's
  involvement level, its delegation policy, whether a checkpoint follows
  the step, the rule for review findings, the hard limits, and the paths of
  the questions file and answers file. Its shape is in
  `involvement-levels.md`. A dispatched skill reads it in place of asking
  the user.
- **Assumption** — a delegated question the subagent answered itself,
  recorded with its evidence in the step report and, where the skill keeps
  one, in the document's own log.
- **Questions file** — `<run directory>/items/<key>/questions/<step>.md`:
  the questions a subagent passes back, and a checkpoint's go-ahead. Each
  follows the decision protocol, from `advance-work-item`'s
  `templates/questions.md`. A decision that no step raised has a file of its
  own beside them, named after the decision.
- **Answers file** — `<run directory>/items/<key>/questions/<step>-answers.md`:
  the user's answers, written by the coordinator, read by the subagent when
  it resumes.
- **Live session** — a session the user talks to directly, started at
  level 4 for a stress test or `/create-plan`'s design decisions. It runs
  one step from a live-session brief, writes its outputs to the item's
  files and its result block to the step's **result file**
  (`<run directory>/items/<key>/steps/<step>-result.md`). The item is
  `paused` with the reason `live session` while it runs.
- **Checkpoint** — a pause the involvement level calls for, after which the
  user's go-ahead is needed (for example after the plan review at level 3).
  See "Checkpoints" in `involvement-levels.md`.
- **Go-ahead** — the user's decision that ends a checkpoint. The go-ahead for a
  pull request is its approval.
- **Approval** — the user's go-ahead for one commit of a pull request, the one
  that the question named. `items/<key>/approved` holds that commit (`seen`),
  the time of the answer (`at`), the commit it covers now (`commit`) and the
  digest of the diff's fingerprint (`diff`), or why there is none
  (`without_diff`). Any other value, such as `true`, is no approval. Only
  `approval.py` writes one. The tick prints `approval <key>` in place of
  `watch <key>` while it is missing and the level (3 or above) or the choice of
  PR review calls for it.
- **Fingerprint** — what a pull request's diff changes, without what a rebase
  alone changes. Its parts, one for each file, are in
  `<run directory>/items/<key>/approved-diffs/`.
- **Carry-over** — `approval.py carry-over`, which moves an approval to a commit
  that the run itself has pushed, when the pull request's diff is still the
  approved one.
- **Lapse** — the end of an approval because the pull request moved to a commit
  that it does not cover. The approval is kept as `items/<key>/lapsed_approval`,
  with the head and the reason, until the user gives a new one.
- **Withdrawal** — `approval.py withdraw`, which ends an approval before the run
  changes the pull request itself, when the user takes it back, or when somebody
  closes the pull request. It does not lapse then, but it is kept in the same
  `lapsed_approval`, with who or what ended it (`withdrawn_by`) and the reason,
  so that the next question can name it. After a lapse or a withdrawal, only a
  question that was asked since can lead to a new approval.
- **Sync commit** — a commit that only brings the tracker's sync record up to
  date.

## Decision protocol

How anyone in a run puts a decision to the user: in conversation, in a live
session or in a questions file. Never through a discrete-option prompt tool.
Give at least:

1. **Target summary** — what the decision is about (below).
2. **Context** — what was being done and what was found, and how often or how
   badly it matters.
3. **Problem** — what must be decided, and why it cannot stay as it is.
4. **Options**, each with its trade-offs, how big it is, and whether it reaches
   beyond this item.
5. **Recommendation**, or recommendations, with the reason.

Add anything else that helps the user decide, and invite them to discuss. The
record says that the question is open before the user is asked: a step's
question in `needs_user`, the coordinator's own as an open decision.

**The target summary** lets a user who runs several items in parallel, and has
not looked at this one for hours, switch back to it and answer without opening
any file. A work item key, a pull request number or a title alone is not a
summary. For an item, give:

- **What it is for**: its work-item ID (never the record key), its title, and
  in a sentence or two the problem it solves, in plain words.
- **Where it sits in the run**: which items depend on it, what it waits for,
  and its current step, each in words and not only by its key or number.
- **What led here**: what happened on it recently that raised the decision.
- **What the decision touches**: the pull request, plan section or criterion,
  with enough of its content quoted or paraphrased.

When the decision is about the run, give the same for the run: what it is for,
its items, where it stands, what led to the question, and what the decision
touches.

**Example of a target summary**

- **What it is for.** DEMO-12, "Keep the form when an upload fails". Today,
  when a file attached to the support form fails to upload, the page reloads
  and the user loses everything they typed. The item keeps the text and sends
  the file again by itself.
- **Where it sits in the run.** It goes first. DEMO-15 (upload progress bar)
  and DEMO-18 (help page on attachments) depend on it. It waits for nothing. It
  is at `W8`, the review of its plan, so no code is written yet.
- **What led here.** The plan was written this morning. Its review found that
  when a file arrives but the server's reply is lost, the retry stores the file
  twice.
- **What the decision touches.** Phase 2 of the plan, which says: "On a failed
  or timed-out upload, send the same file again, up to three times." Nothing in
  the plan lets the server recognise a file it already has.

## Coordination

- **Dispatch** — starting a fresh subagent on one item's next step, with a
  brief that carries the delegation policy and hard limits.
- **Brief** — the complete prompt a dispatched subagent receives. It is all
  the subagent knows, so it carries resolved paths, never placeholders.
- **Result block** — the at most ten lines every dispatched subagent ends
  with, and nothing else:

  ```
  item: <key>   step: <step>   outcome: done | blocked | needs-user | failed
  wrote: <paths>
  pr: <n or none>   checks: <passing | failing: names | pending | none>
  needs-user: <one sentence or none>
  next: <the next step or none>
  ```

- **Tick** — one pass of the coordinator's loop: run `run_state.py tick`,
  dispatch what it lists, check what it lists, report if the cadence says
  so. A tick adds a few lines to the coordinator's context, never more.
  The **cadence prompt** that drives ticks is `/orchestrate-work tick
  <run-id>`, so each tick re-invokes the skill and its script permissions
  apply.
- **Gating hook** — a project (later, plugin) `PreToolUse` hook that allows
  a command only when it runs one of the skills' own scripts, so the
  scripts run without prompting in every turn, not only in the turn that
  invoked their skill.
- **Waits register** — the `waits` object in the state file. Each **wait**
  names the item, what it waits for, the **unblocker** (who can end it),
  what the user can do now, when it is expected, and its **trigger
  condition**: a time (`at`) or a condition a subagent checks.
- **Follow-up item** — the part of a split item that verifies a result
  after a long external wait; it starts when its trigger condition holds. It is
  an added item, finished in the run unless the user defers it.
- **Flow state** — the run's state in one word, with its reason:
  - **moving** — work is in hand and nothing is in trouble;
  - **slow** — work is in hand, but items need the user, are stuck, blocked,
    failed or on hold, or have failing checks;
  - **halted** — nothing can move until someone acts;
  - **finished** — every item is settled or deferred, no `W13` or `W14` is due,
    and no obligation is open.
- **Stuck** — an item that no step, wait, question or hold can move. The tick
  prints `stuck <key>` for it, and the report names it. See "An item that
  nothing moves" in `scheduling.md`.
- **Watch** — `watch_pr.py` running in the background on one pull request,
  printing one line per change of state. The watch of an item's own pull request
  ends once the item's record no longer allows the merge: another next step, a
  hold, an open decision, or an approval that is due and not given. Where an
  approval is required, it merges only the approved commit.
- **Related pull requests** — two pull requests that change at least one path
  in common. A pull request's paths are those the host lists for it, with both
  the old and the new path of a renamed file. Paths under an **ignored prefix**,
  which the project names for `/land-pr`, do not count. When the host lists
  fewer files than it counts, the list is incomplete and the two count as
  related.
- **Staleness check** — what a watch does last before it merges a pull request
  or reports it ready, when its base requires a check. It looks for related pull
  requests of other items of the run that merged into the same base since the CI
  run was created that the required checks come from, or within the minute
  before. Of several runs, the earliest counts. A required check without a run
  counts from when the host recorded it. A merge that the branch already holds
  does not count. With one that counts, the pull request is **stale**, and the
  watch ends. The host says whether and when a pull request merged, never the
  state file.
- **Merge turn** — the right of one watch of a run at a time to do the staleness
  check and merge. The watch holds it until the host shows the merge or refuses
  it. The system frees it when the watch ends, however it ends, so no file needs
  cleaning up.
- **Re-test** — the `update` that a stale pull request gets, and the CI run that
  follows. An item gets two without the user; `items/<key>/re_tests` counts them.
- **Required check** — a check the base branch's protection or rulesets
  require, as the forge reports them. Only required checks block a merge;
  a failure of any other check (an **optional check**) is reported once,
  does not block, and is never rerun. When the base requires no check at
  all, no check blocks: a merge then does not wait for CI, even while it
  runs or fails. When the required set cannot be read, every check is
  required.
- **Transient failure** — a failed check the configuration names as safe
  to rerun, by check name or by a pattern in its failed log.
- **Infrastructure failure** — a check that timed out, was cancelled or
  failed to start; always safe to rerun, up to the rerun limit.
- **Refused merge** — a merge the host rejected. Always a failure, never a
  success.
- **Resume agent** — a subagent started after an interruption, which
  inspects the run directory and the item workspace before it acts.
- **Rule slip** — any action that broke a hard limit, a project rule or
  the user's instructions. Reported to the user at once.
