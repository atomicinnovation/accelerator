---
type: "plan-review"
id: "2026-12-30-PP-1109-apply-user-feedback-to-the-orchestration-skills-review-1"
title: "Plan Review: Apply the First Round of User Feedback to the Orchestration Skills Implementation Plan"
date: "2026-12-30T03:28:52+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-30-PP-1109-apply-user-feedback-to-the-orchestration-skills"
reviewer: "Toby Clemson"
verdict: "REVISE"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "documentation", "compatibility", "safety"]
review_number: 1
review_pass: 1
tags: []
last_updated: "2026-12-30T03:28:52+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Apply the First Round of User Feedback to the Orchestration Skills Implementation Plan

**Verdict:** REVISE

The script design is sound: one shared definition of closure, stable record
keys, and honest red and pin tests. The prose state machine around it is not
ready. The lenses raised 29 major findings, 21 after merging, and none
critical. Most concern a run that is interrupted between two writes, or two
rules that each hold alone and block each other together. Each needs a
sentence, an order of writes or a small guard, not a redesign.

### Cross-Cutting Themes

- **Wait release** (flagged by: architecture, correctness, compatibility,
  safety) — the rule that only a `blocked` item is released, added after the
  stress test, strands an item whose pull request waits for the user's merge; its
  two writes are also in the order that loses the item when interrupted.
- **Taking a deferred item back** (flagged by: architecture, correctness,
  documentation) — a follow-up deferred before `W1.1` becomes `blocked` at
  `W1.1`, where nothing can release it.
- **Agreed work that exists only in the conversation** (flagged by:
  architecture, correctness, safety, documentation) — the journal is written
  after the state, a proposal shares one field with later questions, and recovery
  reads only five journal entries.
- **`blocked` overwritten** (flagged by: architecture, correctness) — a
  checkpoint or an interruption can turn a waiting follow-up into a `ready` one.
- **Interim states between phases** (flagged by: code quality, architecture,
  documentation, compatibility) — the landed write order, the `W10` check and the
  hand-edit ban each contradict something until a later phase.
- **Two identities per item** (flagged by: code quality, correctness,
  compatibility, architecture) — a dependency given by work-item ID is ignored
  without notice, and numeric IDs can collide as record keys.

### Tradeoff Analysis

- **Guards in the script vs guards in the prose**: a hold in `plan_tick` for
  every wait, proposal or pending deferral would be the strongest protection, but
  the item models deferral as a status so that no separate check is needed.
  Recommendation: keep the script small, and give the coordinator one rule for
  letting an item continue and one check of open obligations.

### Findings

#### Major

- 🟡 **Architecture**: The new wait-release rule strands items that wait for the user to merge
  **Location**: Phase 2, Section 6: Scheduling (Releasing a wait) and Section
  7: The coordinator
  Phase 2 releases a wait only when its item is `blocked`, and leaves it in
  place for any other status. But in `orchestrate-work/SKILL.md` section 5 the
  item is marked `running` before the watch, and the row for exit 0 without
  `--merge` only says to ask the user to merge and add a wait; it never sets
  `blocked`.
- 🟡 **Architecture**: A follow-up taken back before its W1.1 is blocked for good
  **Location**: Phase 4, Section 5: Deferring an item (taking a deferred item
  back)
  Phase 4 says a deferred item taken back into the run becomes `blocked` when
  its wait still stands. Phase 2 says a blocked item is never dispatched, and
  that a follow-up's external wait is left in place while the item is still at
  `W1.1`.
- 🟡 **Architecture**: At level 5 the checkpoint overwrites the `blocked` status W1.1 sets
  **Location**: Phase 2, Section 4: W1.1 step 4, with the result table's `done`
  row
  `W1.1` ends a follow-up by setting its run item status to `blocked` while
  returning `outcome: done`. The coordinator's `done` row sets the item
  `paused` when a checkpoint follows, and at level 5 every `done` is a
  checkpoint.
- 🟡 **Architecture**: Repairing the deferral pull request would redirect the item's own landing state
  **Location**: Phase 6: Changes Required (landing a deferred item's file)
  Phase 6 keeps the deferral pull request in `deferral_pr` and watches it 'as
  for the journal PR', whose failures go to `/land-pr repair`. Both `/land-pr
  repair` and `/land-pr update` end by setting the item's `next` to `L7` and
  `status` to `ready`, and section 5 builds the watch from `items/<key>/pr`.
- 🟡 **Architecture**: An agreed split-off item can be lost between W2's end and its record
  **Location**: Phase 4, Section 2: Adding an item, and Section 7: Hand-over
  (recovery item 3)
  Only the coordinator may create a split-off item's record, and it does so
  after `W2` returns. Until then the item exists as a file in `split-off/` and
  a journal entry.
- 🟡 **Code Quality**: A dependency written with a work-item ID silently releases the dependent
  **Location**: Phase 2, Section 6: Scheduling (depends_on and stacked_on hold
  record keys)
  Phase 2 gives an item two identifiers: a record key such as `new-1`, and a
  `work_item` such as `PP-1200`. It then states that a tracker key in
  `depends_on` "counts as an item outside the run and holds nothing".
- 🟡 **Test Coverage**: No test shows that a landed item still runs W14
  **Location**: Phase 1, Section 3: Dispatch (test table for test_run_state.py)
  The plan replaces the general `DISPATCHABLE` status set with
  `POST_LANDING_STEPS = {"W13", "W14"}`. The only positive test of a landed
  item is the existing `test_a_landed_item_runs_its_post_merge_steps`, which
  uses `W13`.
- 🟡 **Test Coverage**: A wait whose item has no record, or that names no item, is untested
  **Location**: Phase 2, Section 3: The report shows the work-item ID; Phase 4,
  Section 4: Long external waits
  `_wait_line` will now look up the wait's item among the records to show its
  `work_item`. Today it prints `wait.get('item', 'run')` and needs no record.
- 🟡 **Test Coverage**: Nobody is told to run the document tests when a document changes
  **Location**: Phase 1, Section 6: Contributor note and document tests
  The new `test_documents.py` guards Markdown rules 'that a later edit could
  break without notice'. No CI lane runs it, and `contributing.md` tells
  contributors to run the tests only 'before every commit that touches a
  script'.
- 🟡 **Correctness**: A deferred stacked item is revived, and can be merged, when its base lands
  **Location**: Phase 4, Section 5: Deferring an item (and OW section 5, watch
  status 0)
  The plan leaves a deferred item's open pull request as it is, but
  `orchestrate-work/SKILL.md:260` still says to dispatch `/land-pr update` for
  every item stacked on a merged one. That stage ends by setting `next` to `L7`
  and `status` to `ready` (`land-pr/SKILL.md:148`).
- 🟡 **Correctness**: The new release rule never releases a wait whose item is not `blocked`, such as a user merge
  **Location**: Phase 2, Section 6: Scheduling, "Releasing a wait"
  The rule removes a wait and sets its item `ready` only when the item is
  `blocked`, and otherwise leaves the wait for a later tick. But when a watch
  ends 0 without `--merge`, the coordinator adds a wait with the user as
  unblocker and sets no status (`orchestrate-work/SKILL.md:261`), so the item
  is still `running` from line 242.
- 🟡 **Correctness**: A follow-up deferred before its draft sync deadlocks when it is taken back
  **Location**: Phase 4, Section 5: Deferring an item, "If the user takes a
  deferred item back"
  The text says to set a returned item `blocked` when its wait still stands.
  For a follow-up whose `next` is still `W1.1`, a blocked item is never
  dispatched, and Phase 2's release rule leaves a follow-up's external wait in
  place while the item is at `W1.1`.
- 🟡 **Correctness**: The journal is written after the state record, but recovery relies on the journal coming first
  **Location**: Phase 4, Sections 2, 5 and 7: Adding an item, Deferring an
  item, recovery item 3
  "Adding an item" records the item in step 2 and journals the decision in step
  3. The new recovery rule covers only the opposite gap: "when the journal says
  an item was agreed and no record exists for it".
- 🟡 **Correctness**: The reordered write leaves a `running` item at W13, which recovery does not clearly cover
  **Location**: Phase 2, Section 7: The coordinator, watch status 0 with
  `--merge`
  The plan sets `next` to `W13` first and `landed` second, so an interruption
  leaves the item `running` at `W13`. Recovery dispatches a resume agent for
  each `running` item "below `L7`" and restarts the watch of each at `L7`
  (`recovery-and-hand-over.md:32-35`).
- 🟡 **Correctness**: A follow-up's `blocked` rests on one write that a checkpoint or an interruption can bypass
  **Location**: Phase 2, Section 4: W1.1 step 4; Phase 4, Section 4: Long
  external waits
  Only the last write of `W1.1` marks a follow-up `blocked`, and nothing checks
  it again. (1) At level 5 every `done` is a checkpoint: `W1.1` returns `done`
  with status `blocked`, the coordinator sets the item `paused`, and the
  go-ahead makes it `ready`.
- 🟡 **Correctness**: Removing the wait before setting the item `ready` can strand it
  **Location**: Phase 2, Section 6: Scheduling, "Releasing a wait"
  The rule says "remove the wait and set its item `ready`", which are two
  separate `run_state.py` calls. If the session stops between them, the item is
  `blocked` with no wait: no tick prints it, and recovery looks only at
  `running` items.
- 🟡 **Documentation**: The coordinator is never told to read a proposal that arrives with outcome `done`
  **Location**: Phase 4, Section 8: Other documents (AWI:204-205), and Section
  6: The coordinator
  Phase 4 lets a step propose a new item as a `scope` question while still
  returning `done`. It says the coordinator reads the questions file whenever
  the `needs-user:` line is not `none`, citing `OW:224` 'from Phase 3'.
- 🟡 **Documentation**: Taking back a deferred draft follow-up leaves it blocked for good
  **Location**: Phase 4, Section 5: Deferring an item ('takes a deferred item
  back')
  The deferral text says an item taken back into the run becomes `blocked` when
  its wait still stands. Phase 2 says a `blocked` item is never dispatched, and
  that a follow-up's external wait is left in place while the item is still at
  `W1.1`.
- 🟡 **Documentation**: W10 still stops a parent whose criterion was split off to a follow-up
  **Location**: Phase 4, Section 3: W2 splits (the interim sentence on W11)
  Phase 4 tells `W11` that a criterion a follow-up was split off to verify does
  not stop the parent. `W10` runs first and is not changed.
- 🟡 **Documentation**: The brief's absolute hand-edit ban contradicts W11's interim exception
  **Location**: Phase 5, Changes Required (the hand-edit rule and `steps` W11)
  Phase 5 puts 'Never edit a file in `meta/work/` by hand' into the common
  ending of every brief and into `AWI`'s Rules. In the same phase, `W11` in
  `steps.md` tells the subagent to change `[ ]` to `[x]` by hand as 'the one
  exception to the rule'.
- 🟡 **Compatibility**: The new release rule never releases the wait for a user's merge
  **Location**: Phase 2, Section 6: Scheduling (Releasing a wait) and Section
  7: The coordinator (Tick step 3)
  The new rule removes a wait and sets its item `ready` only when the item is
  `blocked`; for any other status the wait is left for a later tick. An
  existing wait does not meet that condition.
- 🟡 **Compatibility**: Under non-{tracker} patterns, parallel workspaces can allocate the same ID, which is then used as a record key
  **Location**: Phase 2, Section 1: Glossary (Record key), Section 4: The
  pipeline (W2 split-off move) and Section 5: Entering the workspace; Readings
  of the Item, Record keys
  The plan treats an ID from a pattern such as `{number:04d}` as confirmed and
  uses it as the record key of a split-off item. `accelerator work id next`
  allocates from the files in the current workspace's work directory only
  (`cli/work-cli/src/id/next.rs`), and each item works in its own workspace
  made from the default branch.
- 🟡 **Safety**: Re-planning a stacked dependent by editing only `depends_on` lets it merge into the deferred item's branch
  **Location**: Phase 4, Section 5: Deferring an item (step 1)
  When an item with dependents is deferred, the plan re-plans a dependent with
  `run_state.py set … depends_on`, and says nothing about `stacked_on`, the
  branch or the pull request's base. A stacked dependent's branch contains the
  deferred item's commits and its pull request targets the deferred item's
  branch.
- 🟡 **Safety**: The recovery rule for an unrecorded added item relies on a journal entry that is written after the record
  **Location**: Phase 4, Section 2 (Adding an item) and Section 7 (Hand-over,
  recovery item 3)
  "Adding an item" writes the record at step 2 and the journal entry at step 3.
  The recovery rule covers the opposite case: "when the journal says an item
  was agreed and no record exists for it".
- 🟡 **Safety**: The leftover draft still creates a second issue after the pull request has merged
  **Location**: Phase 2, Section 6: Scheduling (a draft that also exists in
  another working copy)
  The plan tells the user not to sync the other copy of an in-scope draft
  "until this item's pull request has merged", which implies that syncing is
  safe afterwards. The merge does not remove an uncommitted draft, or one on
  another branch.
- 🟡 **Safety**: A finished run can leave a deferred item's only copy in a directory the user is told to remove
  **Location**: Phase 4, Sections 5 and 6: Deferring an item, Finishing the run
  Until Phase 6 lands, a deferred item's only file may be in its workspace or
  in `split-off/` under the run directory, which is gitignored. "Whatever holds
  the only copy of the file is kept", but `orchestrate-work`'s closing section
  still says "Leave the run directory in place; the user removes it", and the
  plan does not change that sentence.
- 🟡 **Safety**: The user's deferral is not on disk while a step or watch is being stopped
  **Location**: Phase 4, Section 5: Deferring an item (steps 2 to 4)
  The plan first waits for a running step to return and stops the watch, then
  sets `deferred`, and only then writes the journal entry. A step can run for
  hours, and in that time the decision exists only in the conversation.
- 🟡 **Safety**: A checkpoint leaves the item `ready`, so a compaction can skip the user's go-ahead
  **Location**: Phase 3, Section 3: Checkpoints and approvals
  At a checkpoint the subagent now writes the go-ahead question and sets
  `needs_user`, "so that the report still shows it after a compaction", but the
  outcome stays `done`. `advance-work-item` then records the status `ready`
  with the next step.
- 🟡 **Safety**: A pending proposal for new work can be overwritten or hidden before the user answers it
  **Location**: Phase 4, Section 8: Other documents (`AWI:204-205`, scope
  proposals)
  A step that finds outside work proposes it in its questions file while its
  outcome stays `done`, so the item moves on. The pointer to it is the item's
  single `needs_user` and `questions` fields.

#### Minor

- 🔵 **Architecture**: Phase 1 needs the landed-ordering fix that sits in Phase 2
  **Location**: Phase 1, Section 3: Dispatch
  Phase 1 stops dispatching a `landed` item whose `next` is not `W13` or `W14`.
  The instruction to set `next` before `landed`, which that guard needs,
  arrives only in Phase 2, section 7.
- 🔵 **Architecture**: Numeric IDs from parallel workspaces can collide as record keys
  **Location**: Readings of the Item (Record keys); Phase 2, Section 1:
  Glossary
  The plan uses any confirmed ID as the record key, including a number under a
  pattern with no tracker. Numbers are allocated from the files in one work
  directory, and each item has its own workspace.
- 🔵 **Architecture**: A scope proposal shares one `needs_user` slot with the next step's questions
  **Location**: Phase 4, Section 8: Other documents (AWI:204-205)
  A step may now return `done` and still leave a `scope` proposal in
  `needs_user` and `questions`. The item's next step can be dispatched at once,
  and it writes and clears the same two fields.
- 🔵 **Architecture**: The 'set the work-item status first' instruction is not stored anywhere
  **Location**: Phase 4, Section 4: Long external waits, point 4
  When a follow-up's wait ends, the coordinator removes the wait and sets the
  run item status to `ready`. The brief of the next step must then carry `Set
  the work-item status first: ready`.
- 🔵 **Architecture**: Every brief forbids the hand edit that W11's interim text requires
  **Location**: Phase 5: Changes Required
  Phase 5 puts 'Never edit a file in `meta/work/` by hand' in the ending of
  every brief and in `/advance-work-item`'s rules. The interim exception for
  ticking criteria is stated only in `steps.md` at `W11`.
- 🔵 **Code Quality**: The merge-order fix lands a phase after the change that needs it
  **Location**: Phase 1, Section 3: Dispatch
  Phase 1 stops dispatching a landed item whose `next` is a step before
  landing. The instruction that avoids that state (set `next` first, then
  `landed`) arrives only in Phase 2, Section 7.
- 🔵 **Code Quality**: The shared predicate in _may_advance has no effect on the result
  **Location**: Phase 1, Section 3: Dispatch (_may_advance)
  `_may_advance` first asks `is_closed_for_this_run(item)`, then tests `status
  == "landed"` inside that branch and `status == "ready"` outside it. The
  function returns the same value for every status if the predicate is removed:
  landed at a post-landing step, or ready.
- 🔵 **Code Quality**: The one definition of statuses does not list the statuses
  **Location**: Phase 1, Sections 2, 4 and 6: item_status.py and its tests
  `item_status.py` is described as the one definition of what a run item status
  means, but it names only `landed`, `done` and `deferred`. The full set of
  nine has no home in code: `BOARD_COLUMNS` holds eight, the cross-script test
  must type all nine by hand, and the glossary test checks only `deferred` and
  the settled ones.
- 🔵 **Code Quality**: The check on the cross-skill import is recorded only in the plan
  **Location**: Implementation Approach (check commands) and Phase 1, Section
  6: Contributor note
  The plan says only a separate run of the report-progress tests shows that
  `render_progress.py` finds `item_status` by itself. In the combined run, the
  orchestrate-work `conftest.py` has already put that folder on `sys.path`.
- 🔵 **Code Quality**: One record key is written three ways after the rename
  **Location**: Phase 2, Sections 1, 5 and 8: record key placeholders
  Phase 2 introduces "record key, written `<key>` in paths" and says a
  half-renamed key misleads. After the phase, the same value is `<key>` in the
  glossary, briefs, steps and coordinator, `{item}` in `advance-work-item` and
  `land-pr`, and `<item>` in the tick output the coordinator reads.
- 🔵 **Test Coverage**: The `"added": true` check cannot fail in Phase 4
  **Location**: Phase 4, Section 9: Document tests
  Phase 4 tests that `scheduling.md` contains `"added": true`, and its success
  criterion says the document tests were seen to fail on the old text. Phase 2,
  Section 6 already puts `"added": true` into that file's JSON example, so this
  check passes before Phase 4 starts.
- 🔵 **Test Coverage**: A substring check for step names would match other steps
  **Location**: Phase 2, Section 9: Document tests
  The test that `scheduling.md` names every step in `PREPARATION_STEPS` is
  described as a plain string check. `W1` is a substring of `W1.1`, `W11`,
  `W12`, `W13` and `W14`.
- 🔵 **Test Coverage**: File-wide 'decision protocol' check does not guard the named sections
  **Location**: Phase 3, Section 5: Document tests
  The test asks only that each file contains 'decision protocol' somewhere.
  `orchestrate-work/SKILL.md` already does so in its `needs-user` result row,
  and `advance-work-item/SKILL.md` in its live-mode text.
- 🔵 **Test Coverage**: Some test rows need their fixture content stated to cover the criteria
  **Location**: Phase 1, Sections 3 and 4; Phase 2, Section 3 (test tables)
  Three rows are broad enough to pass while part of a criterion goes untested.
  (1) The criterion says the run state 'records that an item was added and that
  it was deferred', but no row writes either through `run_state.py`; the
  dispatch tests build dictionaries by hand.
- 🔵 **Test Coverage**: The size test's unit and reason should be in the test itself
  **Location**: Implementation Approach (19,000-byte test) and Testing
  Strategy, Document tests
  The limit is in bytes, but the document tests otherwise read text and
  collapse whitespace. `orchestrate-work/SKILL.md` holds many multi-byte
  characters (dashes, ellipses), so `len()` of the text undercounts.
- 🔵 **Correctness**: Nothing on disk tells the next brief to set the work-item status `ready`
  **Location**: Phase 4, Section 4: Long external waits, point 4
  After a release, the brief of the item's next step must say `Set the
  work-item status first: ready`. `plan_tick` prints dispatches before waits,
  so that brief is built in a later tick, and ticks are stateless.
- 🔵 **Correctness**: A split-off item with a confirmed ID would be copied into `drafts/`
  **Location**: Phase 2, Section 5: Entering the workspace
  An item with a confirmed ID and an item file copies it "in the same way as
  `W1.1` step 1", but that step copies to the `drafts/` folder of the work
  items directory. That is wrong for an item split off under a numeric pattern.
- 🔵 **Correctness**: A proposed new item can be lost while its source item moves on
  **Location**: Phase 4, Section 8: Other documents (AWI:204-205)
  A step proposes a new item through `items/{item}/needs_user` while its
  outcome stays `done`, so the source item keeps advancing. A later step of
  that item that asks its own question overwrites the field and clears it on
  resume.
- 🔵 **Correctness**: Two split-off items can share a confirmed number, and the second overwrites the first's record
  **Location**: Phase 2, Section 1: Glossary, Record key; Phase 4, Section 2:
  Adding an item
  Under a numeric pattern, `/refine-work-item` allocates the next number from
  the files in its own workspace. Two parents split in parallel can both
  allocate `0043`; moving the files out of the workspace also hides them from
  the next allocation.
- 🔵 **Correctness**: A resumed W1.1 may conclude that it does not apply
  **Location**: Phase 2, Section 4: W1.1 Sync draft
  `W1.1` applies "only for an item whose ID starts `draft-`", but step 3 sets
  `work_item` to the tracker key before it commits the promotion and names the
  branch. If it stops there, the resume brief carries the tracker key, so the
  opening condition is false although the commit and the branch are missing.
- 🔵 **Documentation**: 'The same way as W1.1 step 1' sends a confirmed item to the drafts folder
  **Location**: Phase 2, Section 5: Entering the workspace
  An item with a confirmed ID and an item file is told to copy the file 'in the
  same way as `W1.1` step 1'. That step copies to the `drafts/` folder of the
  work items directory, which is only for draft IDs.
- 🔵 **Documentation**: Two rules for when a blocked item is put to the user
  **Location**: Phase 4, Section 5 (first paragraph) against Sections 4 and 6
  'Deferring an item' says that when an item reports `blocked`, put it to the
  user, who answers or defers it. The result table's `blocked` row says to ask
  only 'if the wait cannot end within the run', and 'Long external waits' says
  to ask when only such waits remain.
- 🔵 **Documentation**: The brief that only frames decisions is not said to carry the protocol
  **Location**: Phase 3, Section 3: 'Preparing a decision', and Section 2: The
  two restatements
  Section 2 puts the protocol block in 'Every step brief', which `briefs.md`
  defines as a work-item step, a live session or landing. The new 'Preparing a
  decision' brief is none of these, and its subagent loads no skill that points
  to the glossary.
- 🔵 **Documentation**: Go-ahead questions have no question class
  **Location**: Phase 3, Sections 2 and 3: `questions.md` and checkpoints
  The template keeps the field `Class: {question class from the delegation
  policy}`. Phase 3 now also writes checkpoints, approvals, merges and
  deferrals into questions files.
- 🔵 **Documentation**: 'New work found on the way' has no replacement text and may not name its skill
  **Location**: Phase 5, Changes Required (`scheduling`)
  The first acceptance criterion expects the instructions for 'New work found
  on the way' to name `/create-work-item`. Phase 5 names it in 'Adding an item'
  and 'Resolving the scope' only, and Phase 4 says just that the third section
  'refers to' 'Adding an item'.
- 🔵 **Documentation**: The invented item uses this project's real key prefix
  **Location**: Phase 3, Section 1: The definition (worked example)
  The example uses PP-212, PP-215 and PP-218 'so that no reader can know it
  from elsewhere'. `PP` is this repository's configured Linear team key and its
  items already number above 1100, so these keys probably belong to real,
  unrelated issues.
- 🔵 **Compatibility**: L1's draft refusal names the sync but not the state update that lets a retry succeed
  **Location**: Phase 2, Section 8: Briefs, templates and other skills (LP L1)
  `L1` reads the ID from `work_item`, or from the record key when there is
  none, and refuses a `draft-` ID by naming `/sync-work-items --target <draft
  ID>`. The sync skill does not know about the run state, so nothing updates
  `items/<key>/work_item` after the user runs it.
- 🔵 **Compatibility**: An in-flight landed item still at L7 loses its sync and clean-up without notice
  **Location**: Phase 1, Section 3: Dispatch, and Migration Notes
  The current instruction is to set the item `landed`, then `next` to `W13`. A
  run interrupted between those two writes has a `landed` item at `L7`.
- 🔵 **Compatibility**: Briefs written before the change lack the new work-item ID input
  **Location**: Phase 2, Section 5: Entering the workspace (Inputs)
  `advance-work-item` returns `failed` when any listed input is missing, and
  the plan adds the work-item ID to that list. Live-session briefs are stored
  on disk, and a resume agent is given the original brief, so a run that spans
  the change can present a brief without the new field.
- 🔵 **Safety**: The new `next`-then-`landed` order needs a matching recovery rule
  **Location**: Phase 2, Section 7: The coordinator (watch status 0 with
  `--merge`)
  Setting `next` to `W13` before the status `landed` avoids a stranded landed
  item, but an interruption between the two calls leaves the item `running` at
  `W13` with no agent. Recovery dispatches a resume agent for "each `running`
  item below `L7`" and restarts watches at `L7`, so it is unclear whether `W13`
  is covered.
- 🔵 **Safety**: Removing the wait before setting `ready` can strand a blocked item
  **Location**: Phase 2, Section 6: Scheduling (Releasing a wait)
  The release rule keeps today's order: remove the wait, then set the item
  `ready`. An interruption between the two leaves the item `blocked` with no
  wait, and the tick prints nothing for it.

#### Suggestions

- 🔵 **Architecture**: W3 and W4 need only Q1's answer, not the new item
  **Location**: Implementation Approach; Phase 7, Section 1: The mapping
  Phase 7 holds back two kinds of change. Under option 1, `W3` and `W4` name
  skills that already do the work, so they need only the user's answer.
- 🔵 **Test Coverage**: Document tests in Phases 1 and 2 are not marked red or pin
  **Location**: Phase 1, Section 6 and Phase 2, Section 9: Document tests
  The script tests are marked red or pin, and Phase 3 says which document tests
  fail on the old text. The document tests of Phases 1 and 2 carry no marking,
  although both phases require that 'each red test was seen to fail'.
- 🔵 **Documentation**: `contributing.md` does not gain the separate report-progress test run
  **Location**: Phase 1, Section 6: Contributor note and document tests
  The plan says running `report-progress/tests` on its own matters, because
  only then does it show that `render_progress.py` finds the shared module by
  itself. `contributing.md` documents only the combined command, and the plan
  adds just one sentence about `item_status.py` there.
- 🔵 **Documentation**: State the branch form instead of pointing to `/raise-pr`
  **Location**: Phase 2, Section 4: The pipeline (W1.1 step 3)
  `W1.1` names the branch 'in the form `/raise-pr` uses'. The subagent running
  `W1.1` does not load that skill, and its text describes the form as
  `NNNN-slug` with a four-digit, zero-padded number, which does not obviously
  fit a tracker key.

### Strengths

- ✅ Settled and closed for this run are two named predicates in one shared
  module.
- ✅ A record key that never changes means no re-keying when a draft is
  promoted.
- ✅ The red and pin markings are true of today's code.
- ✅ `W1.1` separates a safe retry from a create whose outcome is unknown.
- ✅ Deferral is only ever the user's decision, and open questions are isolated
  in the last phases.

### Recommended Changes

1. **Give waits one release rule and items one rule for continuing**
   (addresses: wait release, taking an item back, `blocked` overwritten, write
   order)
2. **Write the user's decision down first, and check open obligations at every
   restart and before finishing** (addresses: journal order, lost split-off item,
   proposals, deferral during a running step)
3. **Let the subagent set `paused` at a checkpoint** (addresses: a compaction
   can skip the user's go-ahead)
4. **Unstack a dependent before it is re-planned, and leave closed items out of
   landing updates** (addresses: the two unwanted-merge findings)
5. **Protect the only copy, and remove the stale copy, of a work item's file**
   (addresses: finished run, leftover draft)
6. **Move the landed write order to Phase 1 and extend recovery to `W13` and
   `W14`** (addresses: interim state, recovery)
7. **Give `W10` the exception `W11` has, and let the hand-edit rule admit named
   exceptions** (addresses: `W10`, `W11`)
8. **Resolve a dependency given by work-item ID, and give every item the run
   creates a run-local key** (addresses: two identities)
9. **Repair a deferral pull request through its own brief** (addresses: Phase
   6)
10. **Add the `W14` and unrecorded-item pins, and tell contributors when to run
   the document tests** (addresses: test coverage)

## Per-Lens Results

### Architecture

**Summary**: The structure is sound: one shared definition of item closure,
stable record keys with the work-item ID as an attribute, and open questions
isolated in the last two phases. The weak point is ownership of the run item
status and of the waits. Several new rules assume one writer or one state, but
the plan's other rules or the existing skills break that assumption, which can
strand an item or run it early. The phase order works, but Phase 1 depends on a
fix that sits in Phase 2, and Phase 6 reuses item-landing machinery that writes
to the wrong pull request's state.

**Strengths**:

- Separating 'settled' (releases dependents) from 'closed for this run'
  (finishes the run) in one shared module removes the duplicated set without
  conflating two meanings.
- An immutable record key with `work_item` as an attribute means dependencies,
  waits, events and paths need no re-keying when a draft is promoted.
- The coordinator remains the only creator of item records, and a split-off
  item's data reaches it through files it may read, so the one-item-per-step
  ownership rule holds.
- Phases 1 to 5 depend on no open question, and the plan states what holds in
  the interim for both a deferred item's file and W11's criterion ticks.
- W1.1 is designed for interruption: it detects an earlier promotion, resumes
  at the recording step, and never repeats a create whose outcome is unknown.

**Findings**:

- 🟡 **The new wait-release rule strands items that wait for the user to merge**
  (major, confidence high)
  **Location**: Phase 2, Section 6: Scheduling (Releasing a wait) and Section
  7: The coordinator

  Phase 2 releases a wait only when its item is `blocked`, and leaves it in
  place for any other status. But in `orchestrate-work/SKILL.md` section 5 the
  item is marked `running` before the watch, and the row for exit 0 without
  `--merge` only says to ask the user to merge and add a wait; it never sets
  `blocked`. The journal PR's 'ask the user to merge' wait has no item at all,
  so the rule does not say what to do with it.

  **Impact**: In a run without merge authority, the user merges the pull
  request and the wait's condition holds, but the item is still `running`. The
  wait is never released, no `watch` line is printed, the item never becomes
  `landed`, and it keeps using a parallelism slot while its dependents stay
  held. Today the release sets it `ready`, the watch runs again and the merge
  is found.

  **Suggestion**: In the same phase, make the exit 0 without `--merge` row set
  the item `blocked` when it adds the wait. Check every other place that adds a
  wait for the same gap, and say that a wait with no item is simply removed
  when it holds.

- 🟡 **A follow-up taken back before its W1.1 is blocked for good** (major,
  confidence high)
  **Location**: Phase 4, Section 5: Deferring an item (taking a deferred item
  back)

  Phase 4 says a deferred item taken back into the run becomes `blocked` when
  its wait still stands. Phase 2 says a blocked item is never dispatched, and
  that a follow-up's external wait is left in place while the item is still at
  `W1.1`. For an item deferred before `W1.1` ran, the two rules deadlock.

  **Impact**: The plan asks 'wait or defer' when the split is agreed, so
  deferral before `W1.1` is a normal path. If the user later takes the item
  back, it is `blocked` at `W1.1`: `W1.1` cannot run because the item is
  blocked, and the wait cannot be released because the item is at `W1.1`. The
  run never finishes.

  **Suggestion**: Set a returned item `ready` when its `next` is `W1.1`,
  whatever its waits, since `W1.1` itself marks it `blocked` when it ends. Use
  `blocked` only when `next` is a later step.

- 🟡 **At level 5 the checkpoint overwrites the `blocked` status W1.1 sets**
  (major, confidence high)
  **Location**: Phase 2, Section 4: W1.1 step 4, with the result table's `done`
  row

  `W1.1` ends a follow-up by setting its run item status to `blocked` while
  returning `outcome: done`. The coordinator's `done` row sets the item
  `paused` when a checkpoint follows, and at level 5 every `done` is a
  checkpoint. Two writers therefore set the same field for different reasons,
  and the later one wins.

  **Impact**: After the user's go-ahead the paused item is made `ready`, so the
  next tick dispatches the follow-up's `W3` or `W4` although its external wait
  still stands. The wait is then left in the register because the item is no
  longer `blocked`, so later steps can also run before the condition holds.

  **Suggestion**: Say that when the go-ahead arrives, the coordinator sets the
  item `blocked` if the waits register still holds a wait for it, and `ready`
  otherwise. Better, define this once as the rule for leaving `paused` or
  `deferred`, including the `W1.1` exception.

- 🟡 **Repairing the deferral pull request would redirect the item's own landing
  state** (major, confidence medium)
  **Location**: Phase 6: Changes Required (landing a deferred item's file)

  Phase 6 keeps the deferral pull request in `deferral_pr` and watches it 'as
  for the journal PR', whose failures go to `/land-pr repair`. Both `/land-pr
  repair` and `/land-pr update` end by setting the item's `next` to `L7` and
  `status` to `ready`, and section 5 builds the watch from `items/<key>/pr`.
  The journal PR has no item record to damage; a deferral pull request does.

  **Impact**: If the deferral pull request fails a check or falls behind its
  base, the repair turns the item from `paused` to `ready` at `L7`. The next
  tick prints `watch <item>`, and the coordinator watches, and with merge
  authority may merge, the unfinished pull request the user chose to defer. If
  the item has no `pr`, the watch has no number. The item's real next step is
  also lost.

  **Suggestion**: State how a failed deferral watch is handled without touching
  `next`, `status`, `pr` or `checks`: for example, a brief of its own for
  repair and update that writes only `deferral_pr`, with the coordinator
  restarting that watch itself. This holds only if Q3 confirms the recommended
  option.

- 🟡 **An agreed split-off item can be lost between W2's end and its record**
  (major, confidence medium)
  **Location**: Phase 4, Section 2: Adding an item, and Section 7: Hand-over
  (recovery item 3)

  Only the coordinator may create a split-off item's record, and it does so
  after `W2` returns. Until then the item exists as a file in `split-off/` and
  a journal entry. Recovery finds the gap only through the journal, of which
  `recovery-and-hand-over.md` reads just the last five entries, and nothing in
  the state file shows that an item is owed.

  **Impact**: The user agrees to a split, other items add more than five
  entries while `W2` finishes, and the session compacts just after `W2`
  returns. The resumed coordinator sees the parent `ready` at its next step,
  dispatches it, and never records the follow-up. The run can then report
  `finished` with an added item missing, which breaks the rule this work exists
  to enforce.

  **Suggestion**: Make the debt part of the state. Have `W2` write the list of
  split-off files to its own record, for example `items/<key>/split_off`,
  before it sets `next`; the coordinator unsets it once every item is recorded.
  Recovery and 'Finishing the run' then check that field instead of relying on
  the journal's tail.

- 🔵 **Phase 1 needs the landed-ordering fix that sits in Phase 2** (minor,
  confidence high)
  **Location**: Phase 1, Section 3: Dispatch

  Phase 1 stops dispatching a `landed` item whose `next` is not `W13` or `W14`.
  The instruction to set `next` before `landed`, which that guard needs,
  arrives only in Phase 2, section 7. Until then `orchestrate-work/SKILL.md`
  lists the status first.

  **Impact**: With only Phase 1 merged, an interruption between the two writes
  leaves an item `landed` at `L7`. Today the tick prints its watch again and
  recovers; after Phase 1 it is silent and `W13` never runs. This contradicts
  the claim that each phase leaves the skills consistent and that a run behaves
  as before.

  **Suggestion**: Move the ordering change for the exit 0 with `--merge` row
  into Phase 1, beside the guard that needs it.

- 🔵 **Numeric IDs from parallel workspaces can collide as record keys** (minor,
  confidence medium)
  **Location**: Readings of the Item (Record keys); Phase 2, Section 1:
  Glossary

  The plan uses any confirmed ID as the record key, including a number under a
  pattern with no tracker. Numbers are allocated from the files in one work
  directory, and each item has its own workspace. `W2` also moves a split-off
  file out of its workspace, which frees its number there.

  **Impact**: Two parents split in parallel can each produce item `0050`. The
  second `run_state.py set <run dir> items/0050` replaces the first record
  without a warning, so one added item disappears from the run. Projects using
  the `{tracker}` pattern are not affected.

  **Suggestion**: Give every item the run adds a run-local key (`new-n`) and
  keep confirmed IDs as keys only for items in scope from the start. Failing
  that, tell the coordinator to check that the key is free before recording,
  and to pass a duplicate ID to the user.

- 🔵 **A scope proposal shares one `needs_user` slot with the next step's
  questions** (minor, confidence medium)
  **Location**: Phase 4, Section 8: Other documents (AWI:204-205)

  A step may now return `done` and still leave a `scope` proposal in
  `needs_user` and `questions`. The item's next step can be dispatched at once,
  and it writes and clears the same two fields. Phase 3 also has the
  coordinator unset `needs_user` after an answer.

  **Impact**: If `W5` proposes a new item and `W6` then asks its own question,
  `W6` overwrites the proposal's entry; or the coordinator's unset after the
  `W5` answer clears `W6`'s open question. After a compaction the report no
  longer shows the lost one.

  **Suggestion**: Keep a proposal that does not stop the item in a separate
  field, for example `items/<key>/proposal`, owned by the coordinator once
  written, or have the coordinator move it out of `needs_user` before it
  dispatches the next step.

- 🔵 **The 'set the work-item status first' instruction is not stored anywhere**
  (minor, confidence medium)
  **Location**: Phase 4, Section 4: Long external waits, point 4

  When a follow-up's wait ends, the coordinator removes the wait and sets the
  run item status to `ready`. The brief of the next step must then carry `Set
  the work-item status first: ready`. The tick lists dispatches before waits,
  so that brief is always written in a later tick, and nothing in the state
  file says the line is owed.

  **Impact**: After a compaction, a hand-over or a full budget between the two
  ticks, the coordinator dispatches the step without the line. The item's
  frontmatter, and so the tracker, can stay `blocked` while work goes on. This
  goes against the skill's own rule that state lives on disk.

  **Suggestion**: Let the step work it out: `/advance-work-item` sets the
  work-item status to `ready` through `/update-work-item` when the frontmatter
  says `blocked` and it is starting a step after `W1.1`. Otherwise record a
  flag on the item at release and clear it in that step.

- 🔵 **Every brief forbids the hand edit that W11's interim text requires**
  (minor, confidence medium)
  **Location**: Phase 5: Changes Required

  Phase 5 puts 'Never edit a file in `meta/work/` by hand' in the ending of
  every brief and in `/advance-work-item`'s rules. The interim exception for
  ticking criteria is stated only in `steps.md` at `W11`. If Q1's new item is
  slow, this is the state on `main` for some time.

  **Impact**: A `W11` subagent gets an absolute ban from its brief, which is
  its authority, and a contrary instruction from a reference file. It may pass
  the question back for every item, or leave met criteria unticked, so items
  land without being closed.

  **Suggestion**: Word the rule in the brief and in `/advance-work-item` as
  'except where `steps.md` names an exception', and remove that clause in Phase
  7 together with the interim sentence.

- 🔵 **W3 and W4 need only Q1's answer, not the new item** (suggestion,
  confidence medium)
  **Location**: Implementation Approach; Phase 7, Section 1: The mapping

  Phase 7 holds back two kinds of change. Under option 1, `W3` and `W4` name
  skills that already do the work, so they need only the user's answer. The
  `W11` ticks and the `W2` criterion move also need a new item to be built and
  merged.

  **Impact**: If Q1 is answered early, the `W3` and `W4` mapping still waits
  for unrelated core-skill work, and the final phase is larger than it needs to
  be.

  **Suggestion**: Say that the `W3` and `W4` changes go into whichever phase is
  open once Q1 is answered, and leave only `W11`, the `W2` move and the final
  search waiting for the new item.


### Code Quality

**Summary**: The script changes are small, well named and proportionate: one
shared module of pure predicates, an explicit preparation set, and red tests
kept apart from pins. The main maintainability risk is that splitting the
record key from the work-item ID makes a mis-keyed dependency easy to write,
and the scheduler accepts it silently. The other findings are about guards that
rest on convention (a redundant predicate, a hand-typed status list, a check
command kept only in the plan) and a rename that leaves three placeholders for
one concept.

**Strengths**:

- Settled and closed-for-this-run are modelled as two named predicates because
  they answer different questions, so there is no flag argument or overloaded
  set.
- The regex-based _is_preparation_step is replaced by an explicit
  PREPARATION_STEPS set, which is simpler and states intent directly.
- item_status.py is pure and has no dependencies, and render_progress.py's
  parents[2] path resolves correctly to the sibling skill's scripts folder. The
  sys.path.insert form follows existing practice in explore-pr.
- Tests are labelled red or pin, and existing tests stay untouched as the check
  on old run-state files. This keeps the TDD claim honest.
- work_item_id puts the display fallback in one function, and the reason for
  str() is explained by run_state.py's JSON parsing of values.

**Findings**:

- 🟡 **A dependency written with a work-item ID silently releases the
  dependent** (major, confidence medium)
  **Location**: Phase 2, Section 6: Scheduling (depends_on and stacked_on hold
  record keys)

  Phase 2 gives an item two identifiers: a record key such as `new-1`, and a
  `work_item` such as `PP-1200`. It then states that a tracker key in
  `depends_on` "counts as an item outside the run and holds nothing".
  `_released` skips any dependency not in `items`, so using the wrong
  identifier raises no error and prints nothing. The mistake is easy to make,
  because the coordinator builds the graph from `blocked_by`, which holds
  work-item IDs, and the progress report now shows only work-item IDs.

  **Impact**: Suppose `new-1` has been promoted to `PP-1200` and the
  coordinator re-plans a dependent with `depends_on ["PP-1200"]`. The next tick
  dispatches the dependent at `W5` while `new-1` is still being implemented,
  and no output points to the cause. A wait whose `item` holds a tracker key
  fails in a similar way: `_waits_on_a_deferred_item` does not match it, so the
  wait keeps printing after the item is deferred.

  **Suggestion**: Handle this one case in the script, test-first. When a
  dependency is not a record key but equals some record's `work_item`, either
  resolve it to that record or fail with a message naming both identifiers.
  Dependencies that are truly outside the run still hold nothing, so
  `test_a_dependency_outside_the_run_does_not_hold_an_item` stays unchanged.
  This is narrower than the general key validation the plan rules out.

- 🔵 **The merge-order fix lands a phase after the change that needs it**
  (minor, confidence high)
  **Location**: Phase 1, Section 3: Dispatch

  Phase 1 stops dispatching a landed item whose `next` is a step before
  landing. The instruction that avoids that state (set `next` first, then
  `landed`) arrives only in Phase 2, Section 7. Until then,
  `orchestrate-work/SKILL.md` still says "Set the item `landed`, `next` `W13`",
  although the plan says each phase leaves the skills consistent and can merge
  by itself.

  **Impact**: With only Phase 1 in place, an interruption between the two
  writes leaves an item at `landed`/`L7`. No tick line mentions it and the
  report can say `finished`, so `W13` never runs and nothing shows why. Today
  the tick would still print a `watch` line for it.

  **Suggestion**: Move the "Watch status 0 with `--merge`" bullet from Phase 2,
  Section 7 to Phase 1, next to the `_may_advance` change it protects.

- 🔵 **The shared predicate in _may_advance has no effect on the result**
  (minor, confidence high)
  **Location**: Phase 1, Section 3: Dispatch (_may_advance)

  `_may_advance` first asks `is_closed_for_this_run(item)`, then tests `status
  == "landed"` inside that branch and `status == "ready"` outside it. The
  function returns the same value for every status if the predicate is removed:
  landed at a post-landing step, or ready. The reader has to work through a
  nested condition to find that the outer test decides nothing.

  **Impact**: A maintainer may believe that changing the shared definition
  changes dispatch, when it does not. If a new closed status were added to
  `item_status.py`, dispatch would behave the same with or without the call,
  and no planned test would fail if someone deleted it.

  **Suggestion**: Make the structure carry the rule. For example, extract
  `_has_post_landing_work(item)` for the landed case and write `_may_advance`
  as `_has_post_landing_work(item) or (not is_closed_for_this_run(item) and
  item["status"] == "ready")`. If the call is kept only to meet the item's
  shared-predicate criterion, let the cross-script test be the stated guard of
  that agreement.

- 🔵 **The one definition of statuses does not list the statuses** (minor,
  confidence medium)
  **Location**: Phase 1, Sections 2, 4 and 6: item_status.py and its tests

  `item_status.py` is described as the one definition of what a run item status
  means, but it names only `landed`, `done` and `deferred`. The full set of
  nine has no home in code: `BOARD_COLUMNS` holds eight, the cross-script test
  must type all nine by hand, and the glossary test checks only `deferred` and
  the settled ones.

  **Impact**: If a tenth status is added later, the test meant to prove that
  dispatch and the finished state agree "for each of the nine statuses" still
  passes without covering it. The glossary test does not notice a missing entry
  either.

  **Suggestion**: Add a `STATUSES` constant to `item_status.py`, parametrise
  the cross-script test over it, and have the document test require a glossary
  entry for each member. This adds no runtime validation, so it stays within
  the plan's scope.

- 🔵 **The check on the cross-skill import is recorded only in the plan**
  (minor, confidence high)
  **Location**: Implementation Approach (check commands) and Phase 1, Section
  6: Contributor note

  The plan says only a separate run of the report-progress tests shows that
  `render_progress.py` finds `item_status` by itself. In the combined run, the
  orchestrate-work `conftest.py` has already put that folder on `sys.path`. Yet
  `contributing.md`, which tells contributors what to run and documents only
  the combined command, gains just a sentence about where the definition lives.

  **Impact**: A later contributor who moves a folder or edits the `parents[2]`
  path runs the documented command and sees it pass. The report script then
  fails with `ModuleNotFoundError` in a live run. No CI lane covers these
  tests, so nothing else catches it.

  **Suggestion**: Add one test that runs `render_progress.py` as a subprocess
  on a small run directory, so that the import is proved in any test order and
  the second command is no longer needed. Failing that, add the separate
  command to `contributing.md` with its reason.

- 🔵 **One record key is written three ways after the rename** (minor,
  confidence high)
  **Location**: Phase 2, Sections 1, 5 and 8: record key placeholders

  Phase 2 introduces "record key, written `<key>` in paths" and says a
  half-renamed key misleads. After the phase, the same value is `<key>` in the
  glossary, briefs, steps and coordinator, `{item}` in `advance-work-item` and
  `land-pr`, and `<item>` in the tick output the coordinator reads.
  `advance-work-item` also gains `{work item}`, which differs from `{item}` by
  one word but means the other identifier.

  **Impact**: An editor or a subagent can easily use `{item}` where `{work
  item}` is meant, which would name a branch or document `new-1`: the kind of
  naming error this phase exists to prevent. The planned document test looks
  only for `items/<id>` and `created_as`, so it would not notice.

  **Suggestion**: Use `{key}` in `advance-work-item`, and describe the tick
  lines as `dispatch <key> <step>` and `watch <key>`. In `land-pr`, where `L3`
  must not change, keep `{item}` and define it once at its substitution note as
  the record key, never the work-item ID.


### Test Coverage

**Summary**: The script tests are well aimed. I traced every row marked red or
pin in Phases 1 and 2 against today's run_state.py and render_progress.py, by
reading and not by running, and each marking is true. The nine-status test
joining the two scripts is a strong guard for the shared definition. The main
gaps are one lost-regression case (W14 on a landed item), waits whose item has
no record in the new report code, and document tests that nobody is told to run
when they edit a document.

**Strengths**:

- The red and pin markings are honest. For example, W0, W1.2 and W4.1 really do
  pass as preparation steps under today's regex. The deferred-base stacking,
  deferred-wait and landed-at-W5/W12/L7 cases really do misbehave today.
- One parametrised test runs all nine statuses through both the finished flow
  state and plan_tick, so a second definition of 'closed for this run' in either
  script would be caught.
- Existing tests stay untouched as the old run-state check.
  test_settled_items_share_one_line compares the whole list, so stray `added:` or
  `deferred:` lines would fail it.
- Running the report-progress suite alone is a deliberate check that
  render_progress.py finds the shared module without help from the other suite's
  sys.path.
- The number-valued work_item case covers a real effect of run_state.py parsing
  values as JSON.

**Findings**:

- 🟡 **No test shows that a landed item still runs W14** (major, confidence
  high)
  **Location**: Phase 1, Section 3: Dispatch (test table for test_run_state.py)

  The plan replaces the general `DISPATCHABLE` status set with
  `POST_LANDING_STEPS = {"W13", "W14"}`. The only positive test of a landed
  item is the existing `test_a_landed_item_runs_its_post_merge_steps`, which
  uses `W13`. The new red test lists only steps that must not run (`W5`, `W12`,
  `L7`). Omitting or mistyping `W14` would pass every existing and planned
  test.

  **Impact**: `W14` on a landed item works today, and a project without a
  tracker goes straight to `W14` after the merge. If it were lost, the tick
  would silently never dispatch the clean-up. The report would still say
  `finished`, because `landed` is settled, so nobody would notice the leftover
  workspaces and the item would never become `done`.

  **Suggestion**: Add a pin to the Phase 1 table: 'A landed item is dispatched
  at each post-landing step (`W13`, `W14`)'.

- 🟡 **A wait whose item has no record, or that names no item, is untested**
  (major, confidence medium)
  **Location**: Phase 2, Section 3: The report shows the work-item ID; Phase 4,
  Section 4: Long external waits

  `_wait_line` will now look up the wait's item among the records to show its
  `work_item`. Today it prints `wait.get('item', 'run')` and needs no record.
  The only existing wait test uses an item that has a record, and no planned
  test covers a wait with no `item` or with an unknown one. Phase 4 creates the
  second case on purpose: it adds the follow-up's wait to the register before
  it records the follow-up. The tick's new `_waits_on_a_deferred_item` also has
  no test for a named but unrecorded item.

  **Impact**: With a direct lookup such as `items[wait['item']]`, a report
  between those two writes, or in any run that holds a run-level wait, raises
  `KeyError` and prints nothing. Every planned test would still pass.

  **Suggestion**: Add two pins to the report tests: a wait without an item is
  shown as `run`, and a wait on an unrecorded item is shown by its key. Add one
  pin to the tick tests: a wait on an unrecorded item is still reported.

- 🟡 **Nobody is told to run the document tests when a document changes**
  (major, confidence high)
  **Location**: Phase 1, Section 6: Contributor note and document tests

  The new `test_documents.py` guards Markdown rules 'that a later edit could
  break without notice'. No CI lane runs it, and `contributing.md` tells
  contributors to run the tests only 'before every commit that touches a
  script'. The plan's one added sentence there is about `item_status.py`. The
  separate report-progress run, which the plan says is the only proof of the
  self-contained import, is not added to `contributing.md` either.

  **Impact**: Someone who later edits only `steps.md` or
  `orchestrate-work/SKILL.md` follows the documented process and runs nothing.
  A returned `items/<id>`, a restated protocol or an oversized coordinator file
  would then merge unseen.

  **Suggestion**: In the same Phase 1 edit, change the rule in
  `contributing.md` to 'touches a script or a document of these skills', and
  add the stand-alone `uv run pytest .claude/skills/report-progress/tests`
  command with its reason. This needs no CI lane.

- 🔵 **The `"added": true` check cannot fail in Phase 4** (minor, confidence
  high)
  **Location**: Phase 4, Section 9: Document tests

  Phase 4 tests that `scheduling.md` contains `"added": true`, and its success
  criterion says the document tests were seen to fail on the old text. Phase 2,
  Section 6 already puts `"added": true` into that file's JSON example, so this
  check passes before Phase 4 starts.

  **Impact**: The success criterion cannot be met as written. The check also
  stays green if the instruction in 'Adding an item' is deleted, because the
  example alone satisfies it.

  **Suggestion**: Check inside the 'Adding an item' section for both
  `run_state.py set <run dir> items/<key>` and `"added": true`.

- 🔵 **A substring check for step names would match other steps** (minor,
  confidence high)
  **Location**: Phase 2, Section 9: Document tests

  The test that `scheduling.md` names every step in `PREPARATION_STEPS` is
  described as a plain string check. `W1` is a substring of `W1.1`, `W11`,
  `W12`, `W13` and `W14`. All five names also occur elsewhere in the file, in
  the step plan and the JSON example.

  **Impact**: The sentence listing the released steps could lose `W1` or `W1.1`
  and disagree with the script while the test still passes, and that
  disagreement is what the test exists to catch.

  **Suggestion**: Find the paragraph that lists the preparation steps, extract
  its backticked step names, and compare them as a set with
  `PREPARATION_STEPS`.

- 🔵 **File-wide 'decision protocol' check does not guard the named sections**
  (minor, confidence high)
  **Location**: Phase 3, Section 5: Document tests

  The test asks only that each file contains 'decision protocol' somewhere.
  `orchestrate-work/SKILL.md` already does so in its `needs-user` result row,
  and `advance-work-item/SKILL.md` in its live-mode text. The plan notes that
  the test does not fail for these two today. The acceptance criterion names
  specific sections: 'How to ask for any decision', 'Live mode', 'The questions
  file' and `land-pr`'s 'Decisions'.

  **Impact**: The coordinator's 'How to ask for any decision' could lose its
  reference to the glossary, and the test would stay green because of the
  unrelated table row.

  **Suggestion**: Parametrise the test over (file, section) pairs and search
  only that section's text. It would then also fail on the old text for 'How to
  ask for any decision' and 'The questions file'.

- 🔵 **Some test rows need their fixture content stated to cover the criteria**
  (minor, confidence medium)
  **Location**: Phase 1, Sections 3 and 4; Phase 2, Section 3 (test tables)

  Three rows are broad enough to pass while part of a criterion goes untested.
  (1) The criterion says the run state 'records that an item was added and that
  it was deferred', but no row writes either through `run_state.py`; the
  dispatch tests build dictionaries by hand. (2) 'Any item the user deferred,
  added or not' needs one deferred item with `added` and one without. (3)
  `_trouble` names items in two separate places, by status and by failing
  checks, so 'shows the tracker key in the flow state' needs both.

  **Impact**: For example, the failing-checks part of the flow state could
  still print `new-1` to the user while the single large work_item test passes.

  **Suggestion**: Add one command-line round-trip pin (`set items/new-1
  '{…"added":true…}'`, then `set items/new-1/status deferred`, then read the
  record). State in the other rows that the fixture holds an added and a
  non-added deferred item, and both a blocked item and one with failing checks.

- 🔵 **The size test's unit and reason should be in the test itself** (minor,
  confidence medium)
  **Location**: Implementation Approach (19,000-byte test) and Testing
  Strategy, Document tests

  The limit is in bytes, but the document tests otherwise read text and
  collapse whitespace. `orchestrate-work/SKILL.md` holds many multi-byte
  characters (dashes, ellipses), so `len()` of the text undercounts. The rule
  'move detail to `reference/`; do not raise the number' appears only in this
  plan. The Testing Strategy also says that a test which blocks good wording
  should be removed.

  **Impact**: A test on collapsed text would let the file grow past the
  intended budget. A later contributor at 19,001 bytes sees a bare number and
  is likely to raise it or delete the test.

  **Suggestion**: Measure `path.stat().st_size`, and give the assertion a
  message that says to move detail to `reference/`. State that the 'remove it'
  advice applies to the wording checks and not to this budget.

- 🔵 **Document tests in Phases 1 and 2 are not marked red or pin** (suggestion,
  confidence high)
  **Location**: Phase 1, Section 6 and Phase 2, Section 9: Document tests

  The script tests are marked red or pin, and Phase 3 says which document tests
  fail on the old text. The document tests of Phases 1 and 2 carry no marking,
  although both phases require that 'each red test was seen to fail'. On
  today's text the glossary check fails only for `deferred`, since `landed` and
  `done` already have entries. The size check passes at once.

  **Impact**: The implementer cannot tell which of these must be seen to fail,
  so a check that never could fail may go unnoticed.

  **Suggestion**: Mark them. Phase 1: glossary `deferred` red; `landed`, `done`
  and the size check pins. Phase 2: no `items/<id>` or `created_as` red, `W1.1`
  row order red with `W13` after `W12` a pin, preparation steps red.


### Correctness

**Summary**: The script changes are sound: settled and closed are rightly
separate, and the dispatch, stacking and wait guards behave as described for
every status. The prose transitions around them have gaps. A deferral can be
undone by a landing update, the new wait-release rule never releases a
user-merge wait, a follow-up taken back at W1.1 deadlocks, and several
two-write sequences strand or lose an item if interrupted. Each fix is a
sentence or a reordering, and most belong in Phases 2 and 4.

**Strengths**:

- Keeping `is_settled` (releases dependents) apart from
  `is_closed_for_this_run` (finishes the run) avoids a deferred item releasing
  its dependents, and the stacking exception is closed for a deferred base with a
  pull request.
- A follow-up runs W1.1 before it is blocked, and its wait is written before
  its record, so the normal path neither skips the draft sync nor dispatches the
  follow-up without a wait.
- Refusing to set a `running` item `ready` on a wait release removes a real
  double-dispatch, which at W1.1 could create a second issue.
- Run-local workspace names carry the run id, so `new-1` does not collide
  between runs or with the `<run-id>-journal` workspace.
- W1.1 handles an interruption after the promotion explicitly and never repeats
  a `remote-may-exist` run.

**Findings**:

- 🟡 **A deferred stacked item is revived, and can be merged, when its base
  lands** (major, confidence high)
  **Location**: Phase 4, Section 5: Deferring an item (and OW section 5, watch
  status 0)

  The plan leaves a deferred item's open pull request as it is, but
  `orchestrate-work/SKILL.md:260` still says to dispatch `/land-pr update` for
  every item stacked on a merged one. That stage ends by setting `next` to `L7`
  and `status` to `ready` (`land-pr/SKILL.md:148`). Scenario: B is stacked on A
  and has a pull request; the user defers B; A merges; the coordinator
  dispatches the update for B; B becomes `ready` at `L7`; the next tick prints
  `watch B`.

  **Impact**: The user's deferral is silently undone. With merge authority at
  levels 1 or 2, the deferred pull request is merged, which cannot be taken
  back.

  **Suggestion**: Change the status 0 row to "every item stacked on it that is
  not closed for this run". In "If the user takes a deferred item back", add
  that an item whose base merged meanwhile gets `/land-pr update` first.

- 🟡 **The new release rule never releases a wait whose item is not `blocked`,
  such as a user merge** (major, confidence high)
  **Location**: Phase 2, Section 6: Scheduling, "Releasing a wait"

  The rule removes a wait and sets its item `ready` only when the item is
  `blocked`, and otherwise leaves the wait for a later tick. But when a watch
  ends 0 without `--merge`, the coordinator adds a wait with the user as
  unblocker and sets no status (`orchestrate-work/SKILL.md:261`), so the item
  is still `running` from line 242. Scenario: a run without merge authority;
  the user merges; the check reports that the condition holds; the item is
  `running`, so the wait is left, on this tick and every later one. Today the
  item would become `ready` at `L7`, and the watch would report it merged. Two
  other waits have the same problem: one on a `landed` item, which the plan
  pins as still reported, and the journal PR's wait, which has no item
  (`journal-pr.md:73-75`).

  **Impact**: In every run without merge authority, items stay `running` at
  `L7` for good. They hold budget and their dependents, and the run never
  finishes.

  **Suggestion**: Set the item `blocked` in the "0, without `--merge`" row when
  the wait is added. Complete the rule: when the wait has no item, or its item
  is settled, just remove the wait.

- 🟡 **A follow-up deferred before its draft sync deadlocks when it is taken
  back** (major, confidence high)
  **Location**: Phase 4, Section 5: Deferring an item, "If the user takes a
  deferred item back"

  The text says to set a returned item `blocked` when its wait still stands.
  For a follow-up whose `next` is still `W1.1`, a blocked item is never
  dispatched, and Phase 2's release rule leaves a follow-up's external wait in
  place while the item is at `W1.1`. Neither condition can end the other. This
  is a likely path: Phase 4 asks "wait or defer" when the split is agreed,
  which is before `W1.1` has run.

  **Impact**: The follow-up is stranded for good, even after its external
  condition holds, and the run cannot finish without a second deferral.

  **Suggestion**: State: "If its next step is `W1.1`, set it `ready` (`W1.1`
  marks it `blocked` when it ends), unless it waits for the tracker. Otherwise
  set it `blocked` when its wait still stands, and `ready` when not."

- 🟡 **The journal is written after the state record, but recovery relies on the
  journal coming first** (major, confidence high)
  **Location**: Phase 4, Sections 2, 5 and 7: Adding an item, Deferring an
  item, recovery item 3

  "Adding an item" records the item in step 2 and journals the decision in step
  3. The new recovery rule covers only the opposite gap: "when the journal says
  an item was agreed and no record exists for it". Scenario: the user agrees to
  a new item found on the way; the session stops before the `set`; the new
  session finds neither record nor journal entry. Deferral has the same order:
  the status is written in step 3 and the user's words in step 4.

  **Impact**: An agreed item can vanish and the run finishes without it, or a
  run finishes on a deferral with no journalled words or reason. Both break the
  rule this phase adds.

  **Suggestion**: Journal first and change the state second, in both sections.
  Extend the recovery rule to "agreed or deferred in the journal but not in the
  state file". Also have recovery compare each `split-off/` folder with the
  records, since a split's file can exist with no record.

- 🟡 **The reordered write leaves a `running` item at W13, which recovery does
  not clearly cover** (major, confidence medium)
  **Location**: Phase 2, Section 7: The coordinator, watch status 0 with
  `--merge`

  The plan sets `next` to `W13` first and `landed` second, so an interruption
  leaves the item `running` at `W13`. Recovery dispatches a resume agent for
  each `running` item "below `L7`" and restarts the watch of each at `L7`
  (`recovery-and-hand-over.md:32-35`). `W13` comes after `L7` in the pipeline,
  so read literally it gets neither. The same gap applies to any interrupted
  `W13` or `W14`.

  **Impact**: The merged item stays `running`, holds a budget slot and its
  dependents, and keeps the run open. The old order at least released the
  dependents.

  **Suggestion**: Change the recovery text in the same phase to "each `running`
  item whose next step is not `L7`". Add that an item `running` at `W13` or
  `W14` whose pull request has merged is set back to `landed` and ticked.

- 🟡 **A follow-up's `blocked` rests on one write that a checkpoint or an
  interruption can bypass** (major, confidence medium)
  **Location**: Phase 2, Section 4: W1.1 step 4; Phase 4, Section 4: Long
  external waits

  Only the last write of `W1.1` marks a follow-up `blocked`, and nothing checks
  it again. (1) At level 5 every `done` is a checkpoint: `W1.1` returns `done`
  with status `blocked`, the coordinator sets the item `paused`, and the
  go-ahead makes it `ready`. (2) `next` is written before `status`, so a stop
  between the two leaves the item `running` at its next step; the resume agent
  then runs that step and ends with `ready`. In both cases the release rule
  leaves the wait alone, because the item is not `blocked`.

  **Impact**: Once the parent is settled, the follow-up runs `W5` onwards and
  tries to verify a condition that does not hold yet.

  **Suggestion**: Give the coordinator one rule for the go-ahead, for recovery
  and for taking an item back: an item past `W1.1` that still has a wait is set
  `blocked`, never `ready`. A stronger option is for `plan_tick` to hold an
  item past `W1.1` while the register has a wait for it, with a red test.

- 🟡 **Removing the wait before setting the item `ready` can strand it** (major,
  confidence medium)
  **Location**: Phase 2, Section 6: Scheduling, "Releasing a wait"

  The rule says "remove the wait and set its item `ready`", which are two
  separate `run_state.py` calls. If the session stops between them, the item is
  `blocked` with no wait: no tick prints it, and recovery looks only at
  `running` items. The plan orders the writes with care for a follow-up's
  record and for the landed status, but not here.

  **Impact**: An item waiting for the tracker at `W1.1`, or a follow-up whose
  condition has come, stays `blocked` for good with nothing left to release it.

  **Suggestion**: Set the item `ready` first and remove the wait second. An
  interruption then corrects itself: the wait is printed again and is removed
  or released on a later tick. Say that a leftover wait whose condition has
  already held is simply removed.

- 🔵 **Nothing on disk tells the next brief to set the work-item status
  `ready`** (minor, confidence high)
  **Location**: Phase 4, Section 4: Long external waits, point 4

  After a release, the brief of the item's next step must say `Set the
  work-item status first: ready`. `plan_tick` prints dispatches before waits,
  so that brief is built in a later tick, and ticks are stateless. The released
  record is just `ready`, with no trace of the release.

  **Impact**: After a compaction, or simply on the next tick, the line is
  forgotten and the work item stays `blocked` in its file and the tracker until
  `W4` sets it `ready`.

  **Suggestion**: Make it derivable: the first step after `W1.1` of an added
  item checks whether its work-item status is `blocked` and sets it `ready`. Or
  store a plain field on the record at release that the step unsets.

- 🔵 **A split-off item with a confirmed ID would be copied into `drafts/`**
  (minor, confidence high)
  **Location**: Phase 2, Section 5: Entering the workspace

  An item with a confirmed ID and an item file copies it "in the same way as
  `W1.1` step 1", but that step copies to the `drafts/` folder of the work
  items directory. That is wrong for an item split off under a numeric pattern.

  **Impact**: A confirmed item's file lands in the drafts folder, away from
  where its links and the other items expect it.

  **Suggestion**: Say that it is copied to the work items directory itself and
  committed as the item's first commit; only a draft goes to `drafts/`.

- 🔵 **A proposed new item can be lost while its source item moves on** (minor,
  confidence medium)
  **Location**: Phase 4, Section 8: Other documents (AWI:204-205)

  A step proposes a new item through `items/{item}/needs_user` while its
  outcome stays `done`, so the source item keeps advancing. A later step of
  that item that asks its own question overwrites the field and clears it on
  resume. If the item settles first, the report prints no line for it, so the
  field is never shown.

  **Impact**: If the coordinator compacts before asking, the run can report
  `finished` with a proposal the user never saw.

  **Suggestion**: Have "Finishing the run" and recovery check every record,
  settled ones included, for `needs_user`. Keep the proposal in a field of its
  own, so that a later question cannot clear it.

- 🔵 **Two split-off items can share a confirmed number, and the second
  overwrites the first's record** (minor, confidence medium)
  **Location**: Phase 2, Section 1: Glossary, Record key; Phase 4, Section 2:
  Adding an item

  Under a numeric pattern, `/refine-work-item` allocates the next number from
  the files in its own workspace. Two parents split in parallel can both
  allocate `0043`; moving the files out of the workspace also hides them from
  the next allocation. Both items would take the record key `0043`, and
  `run_state.py set items/0043 '<json>'` replaces the whole record without a
  warning.

  **Impact**: One added item disappears from the run, along with its status and
  dependencies. `{tracker}` patterns are not affected.

  **Suggestion**: In "Adding an item" step 1, check that the key is free. If it
  is taken by a different item, stop and put the duplicate ID to the user.

- 🔵 **A resumed W1.1 may conclude that it does not apply** (minor, confidence
  medium)
  **Location**: Phase 2, Section 4: W1.1 Sync draft

  `W1.1` applies "only for an item whose ID starts `draft-`", but step 3 sets
  `work_item` to the tracker key before it commits the promotion and names the
  branch. If it stops there, the resume brief carries the tracker key, so the
  opening condition is false although the commit and the branch are missing.

  **Impact**: The step may be skipped, leaving the promotion uncommitted and no
  branch.

  **Suggestion**: Commit the promotion and name the branch before recording
  `work_item`. Or add: "A resumed `W1.1` runs to its end even when the ID is
  already a tracker key."


### Documentation

**Summary**: The plan is well grounded. Its claims about the current skills
match the files, and nearly every document criterion has a named phase and
passage. The decision protocol is defined once, with two deliberate
restatements. The remaining problems are places where one passage is updated
and its counterpart is not. An agent would then meet two conflicting
instructions, or a rule whose trigger is never written into the table it
follows.

**Strengths**:

- Terms enter the glossary before any other document uses them, and each phase
  says which rule holds until a later phase completes it.
- The run item status and the work-item status are separated by name, with the
  command or skill that changes each. This removes the main ambiguity in the
  current W4, W11 and W14 text.
- The decision protocol has one definition. The two restatements are justified
  (a subagent sees only its brief), and cheap document tests guard against drift.
- The worked example is tested on a fresh subagent with expected answers
  written in advance, so 'without opening any file' becomes checkable.
- The W1.1 prose covers interruption, an unreachable tracker and
  `remote-may-exist` separately, and agrees with the recovery table in
  `/sync-work-items`.

**Findings**:

- 🟡 **The coordinator is never told to read a proposal that arrives with
  outcome `done`** (major, confidence high)
  **Location**: Phase 4, Section 8: Other documents (AWI:204-205), and Section
  6: The coordinator

  Phase 4 lets a step propose a new item as a `scope` question while still
  returning `done`. It says the coordinator reads the questions file whenever
  the `needs-user:` line is not `none`, citing `OW:224` 'from Phase 3'. But
  Phase 3 changes `OW:224` only for checkpoints and approvals, and Phase 4's
  own list of `OW` edits does not mention this case. The `done` row would still
  end 'Otherwise tick'.

  **Impact**: At level 2, a `W9.1` that returns `done` with a proposed item has
  no checkpoint, so the coordinator just ticks. The user never sees the
  proposal, and `needs_user` stays set on the record. This is the 'new work
  found on the way' route the item wants to work.

  **Suggestion**: Add an explicit edit of the `done` row to Phase 4, Section 6:
  'If `needs-user:` is not `none`, read the questions file, put the question to
  the user and unset `needs_user` after the answer; the item continues unless a
  checkpoint was called for.'

- 🟡 **Taking back a deferred draft follow-up leaves it blocked for good**
  (major, confidence high)
  **Location**: Phase 4, Section 5: Deferring an item ('takes a deferred item
  back')

  The deferral text says an item taken back into the run becomes `blocked` when
  its wait still stands. Phase 2 says a `blocked` item is never dispatched, and
  that a follow-up's external wait is left in place while the item is still at
  `W1.1`. For a follow-up deferred before its `W1.1` ran, the two rules lock
  each other. Phase 4 invites this case by asking 'wait or defer' when the
  split is agreed.

  **Impact**: The user defers a draft follow-up at the split and later takes it
  back. It is set `blocked` with `next` at `W1.1`, so it never syncs. When the
  wait falls due, the release rule leaves it because the item is at `W1.1`. The
  run can then never finish. Phase 6 narrows the case by running `W1.1` first,
  but Phases 1 to 5 may land without it.

  **Suggestion**: Write: 'set its status to `ready` when its next step is
  `W1.1` or no wait stands, and to `blocked` otherwise'. `W1.1` step 4 then
  sets `blocked` itself.

- 🟡 **W10 still stops a parent whose criterion was split off to a follow-up**
  (major, confidence medium)
  **Location**: Phase 4, Section 3: W2 splits (the interim sentence on W11)

  Phase 4 tells `W11` that a criterion a follow-up was split off to verify does
  not stop the parent. `W10` runs first and is not changed. Its table row
  requires a validation report that 'finds no unmet criterion, or the gaps are
  fixed', and its prose says to pass back any gap that cannot be fixed. The
  criterion stays on the parent until Phase 7, and permanently under Q1's
  option 3.

  **Impact**: If the parent's plan carries the long-wait criterion, the `W10`
  subagent finds it unmet, cannot fix it and returns `needs-user`. The parent
  then never reaches the `W11` exception, although the item requires it to be
  settled in the run whatever the user chooses.

  **Suggestion**: Put the same exception in `W10`'s prose and table row, or
  state it once in `steps.md` for both steps. Phase 7 should remove or keep
  both together.

- 🟡 **The brief's absolute hand-edit ban contradicts W11's interim exception**
  (major, confidence medium)
  **Location**: Phase 5, Changes Required (the hand-edit rule and `steps` W11)

  Phase 5 puts 'Never edit a file in `meta/work/` by hand' into the common
  ending of every brief and into `AWI`'s Rules. In the same phase, `W11` in
  `steps.md` tells the subagent to change `[ ]` to `[x]` by hand as 'the one
  exception to the rule'. Only `steps.md` mentions the exception; the brief and
  the Rules state the ban without one.

  **Impact**: A `W11` subagent has a brief and a skill rule that forbid what
  its step tells it to do. A cautious agent follows the brief, leaves the
  criteria unticked and returns `needs-user`, or reports a rule slip. This text
  is live whenever Phases 1 to 5 land before Phase 7.

  **Suggestion**: While the exception exists, let the shared rule admit it, for
  example 'except where your step's instructions in `steps.md` say so'. List
  that clause among the interim text Phase 7 removes.

- 🔵 **'The same way as W1.1 step 1' sends a confirmed item to the drafts
  folder** (minor, confidence high)
  **Location**: Phase 2, Section 5: Entering the workspace

  An item with a confirmed ID and an item file is told to copy the file 'in the
  same way as `W1.1` step 1'. That step copies to the `drafts/` folder of the
  work items directory, which is only for draft IDs.

  **Impact**: In a project with a numeric ID pattern, an item split off at `W2`
  has a confirmed ID. Its first step, read literally, commits
  `drafts/0043-….md` instead of placing the file in the work items directory.

  **Suggestion**: State the destination: 'copy it unchanged to the work items
  directory itself, not `drafts/`, and commit it as the item's first commit'.

- 🔵 **Two rules for when a blocked item is put to the user** (minor, confidence
  medium)
  **Location**: Phase 4, Section 5 (first paragraph) against Sections 4 and 6

  'Deferring an item' says that when an item reports `blocked`, put it to the
  user, who answers or defers it. The result table's `blocked` row says to ask
  only 'if the wait cannot end within the run', and 'Long external waits' says
  to ask when only such waits remain.

  **Impact**: When `W1.1` returns `blocked` because the tracker is briefly
  unreachable, one passage has the coordinator ask for a deferral decision at
  once. The other has it register a wait and retry quietly. Behaviour depends
  on which passage was read last.

  **Suggestion**: Give the `blocked` timing in one place and refer to it. For
  example: `needs-user` and a second `failed` are put to the user at once;
  `blocked` is reported at once and becomes a wait-or-defer decision as 'Long
  external waits' point 5 says.

- 🔵 **The brief that only frames decisions is not said to carry the protocol**
  (minor, confidence medium)
  **Location**: Phase 3, Section 3: 'Preparing a decision', and Section 2: The
  two restatements

  Section 2 puts the protocol block in 'Every step brief', which `briefs.md`
  defines as a work-item step, a live session or landing. The new 'Preparing a
  decision' brief is none of these, and its subagent loads no skill that points
  to the glossary. The plan does not say that it carries the block.

  **Impact**: That subagent sees the template's field prompts, but not the rule
  that a key, number or title alone is no summary, nor the aim that the user
  can answer without opening a file. Its summaries for merges and deferrals may
  be the weakest in the run.

  **Suggestion**: Say that this brief carries the protocol block and the
  absolute path of `questions.md`, and widen the 'Every step brief carries'
  line to match.

- 🔵 **Go-ahead questions have no question class** (minor, confidence medium)
  **Location**: Phase 3, Sections 2 and 3: `questions.md` and checkpoints

  The template keeps the field `Class: {question class from the delegation
  policy}`. Phase 3 now also writes checkpoints, approvals, merges and
  deferrals into questions files. None of the thirteen classes in
  `involvement-levels.md` covers a go-ahead, and that file says every question
  must be put in one.

  **Impact**: Subagents will invent a class or force a wrong one such as
  `scope`. One that applies the delegation policy to the class it picked could
  decide a checkpoint itself.

  **Suggestion**: Let the template's field read 'a question class, or
  `checkpoint` for a go-ahead the user always gives', and say in
  `involvement-levels.md` that a checkpoint is not a delegated question.

- 🔵 **'New work found on the way' has no replacement text and may not name its
  skill** (minor, confidence medium)
  **Location**: Phase 5, Changes Required (`scheduling`)

  The first acceptance criterion expects the instructions for 'New work found
  on the way' to name `/create-work-item`. Phase 5 names it in 'Adding an item'
  and 'Resolving the scope' only, and Phase 4 says just that the third section
  'refers to' 'Adding an item'. No phase gives its new wording.

  **Impact**: A literal check of the criterion, or part (d) of the final
  search, finds a passage that adds an item without naming the skill. The fix
  would then come late, in Phase 7.

  **Suggestion**: Give the section's new text in Phase 4, including 'created
  with `/create-work-item` as its step `W1`'.

- 🔵 **The invented item uses this project's real key prefix** (minor,
  confidence medium)
  **Location**: Phase 3, Section 1: The definition (worked example)

  The example uses PP-212, PP-215 and PP-218 'so that no reader can know it
  from elsewhere'. `PP` is this repository's configured Linear team key and its
  items already number above 1100, so these keys probably belong to real,
  unrelated issues.

  **Impact**: An agent or user reading the glossary may take the example for a
  real item or look it up and find something else. The stated reason for
  inventing the item does not hold.

  **Suggestion**: Use a prefix no tracker here uses, such as `DEMO-12`, in the
  example, the run summary and the expected answers.

- 🔵 **`contributing.md` does not gain the separate report-progress test run**
  (suggestion, confidence high)
  **Location**: Phase 1, Section 6: Contributor note and document tests

  The plan says running `report-progress/tests` on its own matters, because
  only then does it show that `render_progress.py` finds the shared module by
  itself. `contributing.md` documents only the combined command, and the plan
  adds just one sentence about `item_status.py` there.

  **Impact**: Once this work lands, a contributor who breaks the import path
  sees the documented command pass.

  **Suggestion**: Add the second command and its reason to `contributing.md` in
  Phase 1.

- 🔵 **State the branch form instead of pointing to `/raise-pr`** (suggestion,
  confidence medium)
  **Location**: Phase 2, Section 4: The pipeline (W1.1 step 3)

  `W1.1` names the branch 'in the form `/raise-pr` uses'. The subagent running
  `W1.1` does not load that skill, and its text describes the form as
  `NNNN-slug` with a four-digit, zero-padded number, which does not obviously
  fit a tracker key.

  **Impact**: An agent may guess a different form, and `L1` could then create a
  second branch instead of adopting this one.

  **Suggestion**: Write the form out: '`<tracker key>-<short kebab-case slug of
  the title>`, which `/raise-pr` adopts at `L1`'.


### Compatibility

**Summary**: The run-state changes are additive and fall back safely: old
records without work_item, added or deferred tick and render as before, and
every new plain set command passes the script gate. The {tracker} path matches
the documented contracts of /sync-work-items, /create-work-item and
/refine-work-item. Two compatibility breaks need fixing before implementation:
the new wait-release rule strands an existing wait that depends on the old
unconditional release, and record keys for items with non-{tracker} IDs assume
those IDs are unique across workspaces, which the allocator does not guarantee.

**Strengths**:

- Optional fields with whole-record reads and a record-key fallback keep old
  state files readable without a migration, and the untouched existing tests act
  as the compatibility check.
- Work-item IDs from purely numeric patterns are handled: run_state.py parses
  1234 as a JSON number, and the plan coerces it with str before joining or
  escaping.
- The W1.1 text matches the sync skill's documented outcomes (promoted,
  already-promoted, tracker-unreachable, remote-may-exist), always names a target
  and never blindly retries a create that may have landed.
- The scalar run_state.py commands (work_item, status, deferral_pr) contain no
  shell syntax the gate rejects, and the JSON record write is deliberately placed
  in a tick.
- Branch handling is described for both git (detached worktree) and jj (unnamed
  change), and it relies on /raise-pr adopting and advancing an existing branch.

**Findings**:

- 🟡 **The new release rule never releases the wait for a user's merge** (major,
  confidence high)
  **Location**: Phase 2, Section 6: Scheduling (Releasing a wait) and Section
  7: The coordinator (Tick step 3)

  The new rule removes a wait and sets its item `ready` only when the item is
  `blocked`; for any other status the wait is left for a later tick. An
  existing wait does not meet that condition. In `orchestrate-work/SKILL.md`
  section 5, the item is marked `running` before the watch. When the watch
  exits 0 without `--merge`, the coordinator is told only to ask the user to
  merge and add a wait, so the item stays `running`. Today's tick step 3
  releases it unconditionally. The rule also strands any wait on a `landed` or
  `done` item, which the plan deliberately keeps reporting.

  **Impact**: In a run without merge authority, the user merges and the check
  reports that the condition holds, but the item is still `running`, so the
  wait is never released. The item never reaches `landed`, its dependents stay
  held, it keeps a parallelism slot, and the same wait is checked repeatedly. A
  run already in flight in this state gets stuck as soon as the new text loads.

  **Suggestion**: Change the 'ready' row of the watch table to set the item
  `blocked` when it adds the wait. In the release rule, also cover an item left
  `running` at `L7` with no live watch (release it to `ready`) and a wait on a
  settled item (remove the wait and leave the status alone).

- 🟡 **Under non-{tracker} patterns, parallel workspaces can allocate the same
  ID, which is then used as a record key** (major, confidence high)
  **Location**: Phase 2, Section 1: Glossary (Record key), Section 4: The
  pipeline (W2 split-off move) and Section 5: Entering the workspace; Readings
  of the Item, Record keys

  The plan treats an ID from a pattern such as `{number:04d}` as confirmed and
  uses it as the record key of a split-off item. `accelerator work id next`
  allocates from the files in the current workspace's work directory only
  (`cli/work-cli/src/id/next.rs`), and each item works in its own workspace
  made from the default branch. Two workspaces can therefore receive the same
  number. Moving a split-off file out of the parent's workspace also removes
  the only local evidence that its number is taken.

  **Impact**: With 0042 as the highest item on the default branch, two items
  split at `W2` in parallel both allocate 0043. The second `run_state.py set
  <run dir> items/0043 '<json>'` silently replaces the first item's whole
  record, so an agreed item disappears from the run. Two `W1` creations avoid
  the key clash because they use `new-1` and `new-2`, but both get work item
  0043, and two different files with that ID can merge to the default branch.

  **Suggestion**: Require the coordinator to check that a proposed key and
  `work_item` are unused in the run before recording an item, and to handle a
  clash explicitly. Avoid clashes under non-`{tracker}` patterns by running
  `W1` creations and `W2` splits one at a time and passing the run's already
  allocated IDs in the brief. `/create-work-item` accepts a requested ID;
  `/refine-work-item` does not, so a clash there needs a split re-run or a
  pass-back.

- 🔵 **L1's draft refusal names the sync but not the state update that lets a
  retry succeed** (minor, confidence medium)
  **Location**: Phase 2, Section 8: Briefs, templates and other skills (LP L1)

  `L1` reads the ID from `work_item`, or from the record key when there is
  none, and refuses a `draft-` ID by naming `/sync-work-items --target <draft
  ID>`. The sync skill does not know about the run state, so nothing updates
  `items/<key>/work_item` after the user runs it. An old run whose record key
  is itself a draft ID has no `W1.1` in its step plan to do so either.

  **Impact**: After a successful sync, a retried `L1` still reads the draft ID
  and refuses again.

  **Suggestion**: Have the refusal also say that the tracker key must be
  recorded with `run_state.py set <run dir> items/<key>/work_item <tracker
  key>`, or recover by setting the item's `next` to `W1.1` and resuming at `L1`
  afterwards. For an old record keyed by a draft ID, keep the key and add only
  the attribute.

- 🔵 **An in-flight landed item still at L7 loses its sync and clean-up without
  notice** (minor, confidence medium)
  **Location**: Phase 1, Section 3: Dispatch, and Migration Notes

  The current instruction is to set the item `landed`, then `next` to `W13`. A
  run interrupted between those two writes has a `landed` item at `L7`. Today
  the tick prints `watch` for it, so it can recover; after Phase 1 it is never
  dispatched. Phase 2 reverses the write order for new runs, but the Migration
  Notes say no migration is needed, and Phase 1 can merge before Phase 2.

  **Impact**: Such an item counts as settled, so the run can finish without its
  `W13` sync or `W14` clean-up, and nothing reports it.

  **Suggestion**: Move the write-order change into Phase 1 with the dispatch
  change. Add one line to the recovery steps: for a `landed` item whose `next`
  is a step before landing, set `next` to `W13`, or `W14` when no tracker is
  configured.

- 🔵 **Briefs written before the change lack the new work-item ID input**
  (minor, confidence medium)
  **Location**: Phase 2, Section 5: Entering the workspace (Inputs)

  `advance-work-item` returns `failed` when any listed input is missing, and
  the plan adds the work-item ID to that list. Live-session briefs are stored
  on disk, and a resume agent is given the original brief, so a run that spans
  the change can present a brief without the new field.

  **Impact**: A paused live session or an interrupted step that resumes after
  the change fails on its inputs instead of continuing, although the record key
  is the correct ID for every old record.

  **Suggestion**: State in Inputs that when the brief gives no work-item ID,
  the skill reads `work_item` from the item's record and otherwise uses the
  record key. This is the fallback the plan already defines for `L1` and the
  report.


### Safety

**Summary**: The plan guards the most dangerous single action, creating a
tracker issue, well: syncs are targeted, `remote-may-exist` is never retried,
and a running item is never re-released. The remaining risks sit between steps.
Deferring the base of a stacked item can lead to an unwanted merge into the
deferred branch. Several agreed decisions exist only in the conversation or in
one overwritable field when a compaction hits. Two places leave the only copy,
or a stale second copy, of a work item where routine cleanup or a routine sync
does harm. All are fixable with short wording changes or small changes of
order; none needs a redesign.

**Strengths**:

- `W1.1` separates the safe retry (`tracker-unreachable`, nothing sent) from
  `remote-may-exist`, and checks for an earlier promotion before it syncs again.
  This matches the sync engine's own recovery rules.
- Every sync names its target, at `W1.1` and at `W13`, so one item's step
  cannot promote every draft in a workspace.
- A wait releases only a `blocked` item, which prevents double dispatch and a
  second `W1.1`.
- `deferred` is closed but not settled, its stacking exception is fixed
  test-first, and the shared predicate makes dispatch and `finished` agree.
- Deferral is only ever the user's decision. It stops a live watch first and
  treats an already merged item as landed.
- `land-pr` refuses draft IDs independently of the scheduler, which gives a
  second barrier.

**Findings**:

- 🟡 **Re-planning a stacked dependent by editing only `depends_on` lets it
  merge into the deferred item's branch** (major, confidence high)
  **Location**: Phase 4, Section 5: Deferring an item (step 1)

  When an item with dependents is deferred, the plan re-plans a dependent with
  `run_state.py set … depends_on`, and says nothing about `stacked_on`, the
  branch or the pull request's base. A stacked dependent's branch contains the
  deferred item's commits and its pull request targets the deferred item's
  branch. With the dependency removed, `_released` returns true, so the tick
  prints `watch` for it. `watch_pr.py` reads the required checks of the pull
  request's own base. An unprotected item branch has none, so the watch waits
  for no check and merges.

  **Impact**: Item B is stacked on A. The user defers A and says to go on with
  B. B merges into A's unfinished branch without waiting for CI, is recorded
  `landed`, and the run finishes although B's change never reached the default
  branch. If B is only retargeted, A's deferred commits land with it.

  **Suggestion**: For a stacked dependent, require this order before
  `depends_on` changes: take the deferred item's commits out of its branch,
  unset `stacked_on`, retarget any open pull request to the default branch and
  re-run the checks (a `/land-pr update` whose brief says the base was
  deferred, not merged). If the commits cannot be separated, the dependent is
  deferred too.

- 🟡 **The recovery rule for an unrecorded added item relies on a journal entry
  that is written after the record** (major, confidence high)
  **Location**: Phase 4, Section 2 (Adding an item) and Section 7 (Hand-over,
  recovery item 3)

  "Adding an item" writes the record at step 2 and the journal entry at step 3.
  The recovery rule covers the opposite case: "when the journal says an item
  was agreed and no record exists for it". An interruption before step 2
  therefore leaves neither a record nor a journal entry, and the rule cannot
  fire. Recovery also reads only the last five journal entries.

  **Impact**: The parent's `W2` moves a split-off draft to `<run
  dir>/items/<key>/split-off/` and returns. The coordinator is compacted before
  it records the item. The parent lands, every recorded item is settled, and
  the run reports `finished` with agreed work missing and its only file in a
  gitignored folder.

  **Suggestion**: Journal the agreement first, then write the record. Also make
  recovery, and "Finishing the run", compare each `items/*/split-off/` file
  with the records, so that detection does not depend on the journal.

- 🟡 **The leftover draft still creates a second issue after the pull request
  has merged** (major, confidence high)
  **Location**: Phase 2, Section 6: Scheduling (a draft that also exists in
  another working copy)

  The plan tells the user not to sync the other copy of an in-scope draft
  "until this item's pull request has merged", which implies that syncing is
  safe afterwards. The merge does not remove an uncommitted draft, or one on
  another branch. The promotion code (`cli/work-adapters/src/promotion.rs`)
  looks first for an item whose `id` is the draft ID, and checks aliases only
  when there is none. The promotion record that would stop a second create is
  gitignored and exists only in the item workspace.

  **Impact**: The user pulls the merged item and runs a plain
  `/sync-work-items` in the main checkout. The old file in `drafts/` still has
  its draft ID, so it is promoted and a duplicate tracker issue is created,
  which a VCS revert cannot undo.

  **Suggestion**: Tell the user never to sync that copy, and to move it aside
  or delete it once the merged item is in that checkout and before the next
  sync there. Repeat it in the closing report for each such draft. Also say
  that the `split-off/` copy is obsolete once `W1.1` has recorded the tracker
  key.

- 🟡 **A finished run can leave a deferred item's only copy in a directory the
  user is told to remove** (major, confidence high)
  **Location**: Phase 4, Sections 5 and 6: Deferring an item, Finishing the run

  Until Phase 6 lands, a deferred item's only file may be in its workspace or
  in `split-off/` under the run directory, which is gitignored. "Whatever holds
  the only copy of the file is kept", but `orchestrate-work`'s closing section
  still says "Leave the run directory in place; the user removes it", and the
  plan does not change that sentence. The plan expects that Phases 1 to 5 may
  ship without Phase 6.

  **Impact**: A follow-up is split off and deferred before `W1.1`. The run
  closes as `finished`, the user clears old run directories as invited, and the
  work item is lost with no tracker issue and no history. The only warning is a
  line in a journal entry.

  **Suggestion**: In Phase 4, make "Finishing the run" list to the user every
  path that holds the only copy of a deferred item, and say not to remove that
  workspace or run directory until the file is on the default branch. Phase 6
  can then drop the warning.

- 🟡 **The user's deferral is not on disk while a step or watch is being
  stopped** (major, confidence medium)
  **Location**: Phase 4, Section 5: Deferring an item (steps 2 to 4)

  The plan first waits for a running step to return and stops the watch, then
  sets `deferred`, and only then writes the journal entry. A step can run for
  hours, and in that time the decision exists only in the conversation. When
  the step returns it sets the status to `ready` itself.

  **Impact**: The user defers an item during a long step and the coordinator is
  compacted. The step returns `ready`, the tick dispatches the next step, and
  under merge authority the item can go on to merge although the user deferred
  it. Likewise, a session that dies after stopping the watch leaves the item
  `running` at `L7`, and recovery restarts that watch with its merge option.

  **Suggestion**: Write the journal entry with the user's words first, and mark
  the record at once in a field the step does not write, for example
  `items/<key>/deferral_requested`. Have the coordinator check it before every
  dispatch and watch, and have recovery complete any deferral that is marked
  but not yet `deferred`.

- 🟡 **A checkpoint leaves the item `ready`, so a compaction can skip the user's
  go-ahead** (major, confidence high)
  **Location**: Phase 3, Section 3: Checkpoints and approvals

  At a checkpoint the subagent now writes the go-ahead question and sets
  `needs_user`, "so that the report still shows it after a compaction", but the
  outcome stays `done`. `advance-work-item` then records the status `ready`
  with the next step. `run_state.py tick` looks at status, next step and
  dependencies, never at `needs_user`. Only the coordinator's later change to
  `paused` holds the item.

  **Impact**: At level 3 the plan review `W8` ends at a checkpoint and the
  session is compacted or restarted before the coordinator sets `paused`. The
  first tick after the resume prints `dispatch <item> W9.1`, and implementation
  starts on a plan the user has not approved, while the report says the item
  needs them.

  **Suggestion**: Have the subagent set the status `paused` itself when the
  authority block calls for a checkpoint, as `land-pr`'s `L6` already does. The
  coordinator sets `ready` when the user agrees. The outcome in the result
  block can stay `done`.

- 🟡 **A pending proposal for new work can be overwritten or hidden before the
  user answers it** (major, confidence medium)
  **Location**: Phase 4, Section 8: Other documents (`AWI:204-205`, scope
  proposals)

  A step that finds outside work proposes it in its questions file while its
  outcome stays `done`, so the item moves on. The pointer to it is the item's
  single `needs_user` and `questions` fields. The next step can overwrite both,
  and clears `needs_user` when its own questions are answered. For a `landed`
  or `done` item, `render_progress.py` prints no item line, so a pending
  `needs_user` is not shown and does not stop `finished`.

  **Impact**: `W9.1` proposes an item for a defect, `W9.2` starts at once and
  asks its own question, and the answer clears the field. Or `W13` proposes one
  and the item becomes `done`. After a compaction nothing points to the
  proposal, and the run is declared finished without the user ever having seen
  it.

  **Suggestion**: Have the coordinator record each proposal under its own key
  when the result block arrives, for example as a wait with the user as
  unblocker, and remove it only after the answer. Add to "Finishing the run"
  that no question or proposal may still be unanswered, whatever the item's
  status.

- 🔵 **The new `next`-then-`landed` order needs a matching recovery rule**
  (minor, confidence medium)
  **Location**: Phase 2, Section 7: The coordinator (watch status 0 with
  `--merge`)

  Setting `next` to `W13` before the status `landed` avoids a stranded landed
  item, but an interruption between the two calls leaves the item `running` at
  `W13` with no agent. Recovery dispatches a resume agent for "each `running`
  item below `L7`" and restarts watches at `L7`, so it is unclear whether `W13`
  is covered. If it is resumed, the item goes to `ready` at `W14` without
  having been `landed`, and the `/land-pr update` of the items stacked on it is
  never dispatched.

  **Impact**: A merged item can hold a parallelism slot and its dependents, and
  a stacked pull request can keep a merged branch as its base.

  **Suggestion**: Add to "After a restart": a `running` item at `W13` or `W14`
  with no live agent has merged. Set it `landed`, dispatch `/land-pr update`
  for each item stacked on it, then tick.

- 🔵 **Removing the wait before setting `ready` can strand a blocked item**
  (minor, confidence high)
  **Location**: Phase 2, Section 6: Scheduling (Releasing a wait)

  The release rule keeps today's order: remove the wait, then set the item
  `ready`. An interruption between the two leaves the item `blocked` with no
  wait, and the tick prints nothing for it. `W1.1` now makes this path common,
  because every tracker outage uses it.

  **Impact**: The item is never dispatched again until someone notices it in
  the report as blocked for no stated reason, so an unattended run can halt
  overnight.

  **Suggestion**: Add to recovery and to the quiet-moment check: a `blocked`
  item with no wait in the register gets its wait again or is set `ready`. This
  also covers a `W1.1` that returned `blocked` before the coordinator added the
  tracker wait.

---
*Review generated by /accelerator:review-plan*
