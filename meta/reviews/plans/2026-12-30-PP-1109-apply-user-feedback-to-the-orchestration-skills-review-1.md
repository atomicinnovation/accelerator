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
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "documentation", "compatibility", "safety"]
review_number: 1
review_pass: 4
tags: []
last_updated: "2026-12-30T03:38:45+00:00"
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

## Re-Review (Pass 2) — 2026-12-30T03:34:55+00:00

**Verdict:** REVISE

### Previously Identified Issues

- ✅ **Architecture**: The new wait-release rule strands items that wait for the user to merge — Resolved
- ✅ **Architecture**: A follow-up taken back before its W1.1 is blocked for good — Resolved
- ✅ **Architecture**: At level 5 the checkpoint overwrites the `blocked` status W1.1 sets — Resolved
- ✅ **Architecture**: Repairing the deferral pull request would redirect the item's own landing state — Resolved
- ✅ **Architecture**: An agreed split-off item can be lost between W2's end and its record — Resolved
- ✅ **Architecture**: Phase 1 needs the landed-ordering fix that sits in Phase 2 — Resolved
- ✅ **Architecture**: Numeric IDs from parallel workspaces can collide as record keys — Resolved
- ✅ **Architecture**: A scope proposal shares one `needs_user` slot with the next step's questions — Resolved
- ✅ **Architecture**: The 'set the work-item status first' instruction is not stored anywhere — Resolved
- ✅ **Architecture**: Every brief forbids the hand edit that W11's interim text requires — Resolved
- ✅ **Architecture**: W3 and W4 need only Q1's answer, not the new item — Resolved
- ✅ **Code Quality**: A dependency written with a work-item ID silently releases the dependent — Resolved
- ✅ **Code Quality**: The merge-order fix lands a phase after the change that needs it — Resolved
- ✅ **Code Quality**: The shared predicate in _may_advance has no effect on the result — Resolved
- 🔵 **Code Quality**: The one definition of statuses does not list the statuses — Still present
  Deliberately not adopted. The constant would have only test users and I can
  show no failure in the planned behaviour, so I do not raise it again.
- ✅ **Code Quality**: The check on the cross-skill import is recorded only in the plan — Resolved
- ✅ **Code Quality**: One record key is written three ways after the rename — Resolved
- ✅ **Test Coverage**: No test shows that a landed item still runs W14 — Resolved
- ✅ **Test Coverage**: A wait whose item has no record, or that names no item, is untested — Resolved
- ✅ **Test Coverage**: Nobody is told to run the document tests when a document changes — Resolved
- ✅ **Test Coverage**: The `"added": true` check cannot fail in Phase 4 — Resolved
- ✅ **Test Coverage**: A substring check for step names would match other steps — Resolved
- ✅ **Test Coverage**: File-wide 'decision protocol' check does not guard the named sections — Resolved
- ✅ **Test Coverage**: Some test rows need their fixture content stated to cover the criteria — Resolved
- ✅ **Test Coverage**: The size test's unit and reason should be in the test itself — Resolved
- ✅ **Test Coverage**: Document tests in Phases 1 and 2 are not marked red or pin — Resolved
- ✅ **Correctness**: A deferred stacked item is revived, and can be merged, when its base lands — Resolved
- ✅ **Correctness**: The new release rule never releases a wait whose item is not `blocked`, such as a user merge — Resolved
- ✅ **Correctness**: A follow-up deferred before its draft sync deadlocks when it is taken back — Resolved
- ✅ **Correctness**: The journal is written after the state record, but recovery relies on the journal coming first — Resolved
- ✅ **Correctness**: The reordered write leaves a `running` item at W13, which recovery does not clearly cover — Resolved
- ✅ **Correctness**: A follow-up's `blocked` rests on one write that a checkpoint or an interruption can bypass — Resolved
- ✅ **Correctness**: Removing the wait before setting the item `ready` can strand it — Resolved
- ✅ **Correctness**: Nothing on disk tells the next brief to set the work-item status `ready` — Resolved
- ✅ **Correctness**: A split-off item with a confirmed ID would be copied into `drafts/` — Resolved
- ✅ **Correctness**: A proposed new item can be lost while its source item moves on — Resolved
- ✅ **Correctness**: Two split-off items can share a confirmed number, and the second overwrites the first's record — Resolved
- ✅ **Correctness**: A resumed W1.1 may conclude that it does not apply — Resolved
- ✅ **Documentation**: The coordinator is never told to read a proposal that arrives with outcome `done` — Resolved
- ✅ **Documentation**: Taking back a deferred draft follow-up leaves it blocked for good — Resolved
- ✅ **Documentation**: W10 still stops a parent whose criterion was split off to a follow-up — Resolved
- ✅ **Documentation**: The brief's absolute hand-edit ban contradicts W11's interim exception — Resolved
- ✅ **Documentation**: 'The same way as W1.1 step 1' sends a confirmed item to the drafts folder — Resolved
- ✅ **Documentation**: Two rules for when a blocked item is put to the user — Resolved
- ✅ **Documentation**: The brief that only frames decisions is not said to carry the protocol — Resolved
- ✅ **Documentation**: Go-ahead questions have no question class — Resolved
- ✅ **Documentation**: 'New work found on the way' has no replacement text and may not name its skill — Resolved
- ✅ **Documentation**: The invented item uses this project's real key prefix — Resolved
- ✅ **Documentation**: `contributing.md` does not gain the separate report-progress test run — Resolved
- ✅ **Documentation**: State the branch form instead of pointing to `/raise-pr` — Resolved
- 🟡 **Compatibility**: The new release rule never releases the wait for a user's merge — Partially resolved
  Resolved for new runs: 'ready to merge' now sets the item `blocked`, and
  waits on items with any other status are removed. Old runs are repaired only
  by the recovery steps, so a run that ticks across the change without a resume
  still strands the item; see the minor finding.
- 🟡 **Compatibility**: Under non-{tracker} patterns, parallel workspaces can allocate the same ID, which is then used as a record key — Partially resolved
  The record overwrite is resolved: created and split-off items always get a
  run-local key, and 'Adding an item' checks for an ID already held. That check
  does not cover an ID that `W1` allocates after the record exists; see the
  minor finding.
- ✅ **Compatibility**: L1's draft refusal names the sync but not the state update that lets a retry succeed — Resolved
- ✅ **Compatibility**: An in-flight landed item still at L7 loses its sync and clean-up without notice — Resolved
- ✅ **Compatibility**: Briefs written before the change lack the new work-item ID input — Resolved
- 🟡 **Safety**: Re-planning a stacked dependent by editing only `depends_on` lets it merge into the deferred item's branch — Partially resolved
  Resolved for an item stacked directly on the deferred one: it is held,
  unstacked and retargeted before `depends_on` changes. Items further up the
  stack are not covered; see the new finding.
- ✅ **Safety**: The recovery rule for an unrecorded added item relies on a journal entry that is written after the record — Resolved
- ✅ **Safety**: The leftover draft still creates a second issue after the pull request has merged — Resolved
- ✅ **Safety**: A finished run can leave a deferred item's only copy in a directory the user is told to remove — Resolved
- 🟡 **Safety**: The user's deferral is not on disk while a step or watch is being stopped — Partially resolved
  The journal entry now comes first, and `deferring` covers a running step in
  Phase 4. Two gaps remain: recovery may restart the watch before it checks the
  journal, and Phase 6 acts before `deferring` is set. See the new findings.
- ✅ **Safety**: A checkpoint leaves the item `ready`, so a compaction can skip the user's go-ahead — Resolved
- ✅ **Safety**: A pending proposal for new work can be overwritten or hidden before the user answers it — Resolved
- ✅ **Safety**: The new `next`-then-`landed` order needs a matching recovery rule — Resolved
- ✅ **Safety**: Removing the wait before setting `ready` can strand a blocked item — Resolved

### New Issues Introduced

- 🟡 **Architecture**: Updating stacked items sends an unfinished item straight to its watch (major)
  **Location**: Phase 1, Section 3: Dispatch (OW:260 and recovery:32-35)

  Phase 1 rewrites the merged row to dispatch `/land-pr update` for every
  stacked item that is not closed for this run, and adds the same dispatch to
  recovery. The plan notes that this stage ends by setting the item `ready` at
  `L7`, but guards only against deferred items. A stacked item is normally
  still in `W5` to `W11` when its base merges, because stacking releases it as
  soon as the base has a pull request. The fault exists today, but the plan
  edits this row and adds a second place that triggers it.

  **Impact**: Y is stacked on X and is at `W9.2` when X merges. The update sets
  Y to `L7` and `ready`, so the next tick prints `watch Y` for an item with no
  pull request, and its remaining phases, validation and landing preparation
  are skipped. If Y's step is running, two agents also work in one workspace.

  **Suggestion**: In both places, dispatch `/land-pr update` only for an open
  stacked item that has a pull request and no running step, as the 'takes a
  deferred item back' text already half does. For an item without a pull
  request, say when its branch is moved onto the default branch, without
  changing its `next`. For a running item, wait until its step returns.

- 🟡 **Architecture**: Unstacking ignores a dependent's running step and cannot be recovered (major)
  **Location**: Phase 4, Section 5: Deferring an item, step 5

  Step 4 lets a running step of the deferred item return first, but step 5 has
  no such rule for a stacked dependent. It sets the dependent `paused` and
  dispatches 'Unstacking an item' into its workspace at once. The unstacking
  work is also not recorded: `paused` has no reason, and 'Open obligations'
  does not list it.

  **Impact**: X is deferred while Y, stacked on it, has a subagent on `W9.2`.
  The unstacking agent rebases Y's workspace while the other edits and commits
  there, and that step then overwrites `paused` with `ready`. Separately, if
  the session ends while unstacking runs, the new coordinator sees Y `paused`
  with no question and no agent to resume, so Y stays there and the run cannot
  finish.

  **Suggestion**: Let a running step of the dependent return before pausing it.
  Set `paused_for` to `unstacking`, and add a line to 'Open obligations':
  dispatch the brief again for such an item, then finish the changes to
  `stacked_on` and `depends_on`.

- 🟡 **Architecture**: Phase 6 pauses the item before its running step has returned (major)
  **Location**: Phase 6: Changes Required (insertion before step 4)

  Phase 6 lands the item's file and sets the item `paused` for `deferral`
  before step 4 of 'Deferring an item'. But step 4 is where `deferring` is set
  and a running step is allowed to return. In addition, 'Open obligations' says
  an item deferred in the journal but not in the state file is recorded now,
  and Phase 6 does not amend that for an item whose file is still being landed.

  **Impact**: If the user defers an item with a step running, that step ends by
  replacing `paused` with `ready`. The next tick dispatches further work, and
  after `L6` it can watch and merge the item the user deferred, because
  `deferring` was never set. Separately, after a restart the journal comparison
  can mark the item `deferred` at once, so its file's pull request is no longer
  watched and the file may never reach `main`.

  **Suggestion**: Put the file's landing inside step 4: set `deferring`, let
  the step return, land the file while the item is `paused` for `deferral`, and
  only then set `deferred` and unset `deferring`. In 'Open obligations', say
  that an item `paused` for `deferral` continues at its file's pull request,
  including when no `deferral_pr` is recorded yet. This applies if Q3 confirms
  the recommended option.

- 🟡 **Correctness**: Deferring a `needs-user` item leaves an open obligation that blocks the finish (major)
  **Location**: Phase 4, Section 7: Open obligations; Section 5: Deferring an
  item

  "Open obligations" treats `needs_user` on any item that is not `needs-user`
  or `paused` as an unanswered question: "Ask it". "Deferring an item" changes
  only the status and never unsets `needs_user`. Scenario: an item reports
  `needs-user`; the user answers by deferring it; the record is now `deferred`
  with `needs_user` still set. The same happens when a merged item's `W13`
  needs the user, who leaves it there, and it is set back to `landed` with
  `next` `null`.

  **Impact**: This is the main path to a deferral. At every recovery, and
  before the run may finish, the user is asked a question they have already
  settled, and the run counts as having an open obligation.

  **Suggestion**: Unset `needs_user` when the deferral is recorded and when an
  item is set back to `landed`. Have the obligation skip deferred items, so an
  interruption between the two writes does no harm. The questions file still
  holds the question if the item is taken back.

- 🟡 **Correctness**: Unstacking can collide with the dependent's running step, and an interruption strands it (major)
  **Location**: Phase 4, Section 5: Deferring an item, step 5 (unstacking)

  Step 4 waits for the deferred item's own running step, but step 5 does not
  wait for the dependent's. Scenario 1: B is stacked on A and is `running` at
  `W9.2` when the user defers A. The coordinator sets B `paused` and dispatches
  "Unstacking an item" in B's workspace, so one agent rebases while the other
  edits and commits; `W9.2` then overwrites `paused` with `ready`. Scenario 2:
  the session stops during the unstacking, or between unsetting `stacked_on`
  and changing `depends_on`. Recovery restarts only `running` items, and "Open
  obligations" does not list a `paused` item without a question or an
  unfinished re-plan.

  **Impact**: B's work can be corrupted in the first case. In the second, B
  stays `paused`, or is held at `W5` behind a deferred item for good.

  **Suggestion**: Say "let the dependent's running step return first". Before
  starting, set a plain field on the dependent, such as `items/<key>/unstacking
  true`; unset it last; and add it to "Open obligations": "finish the
  unstacking and the re-plan". Also list there any open item past preparation
  that depends on a deferred one.

- 🟡 **Correctness**: The landing update still goes to stacked items with no pull request or with a step running (major)
  **Location**: Phase 1, Section 3: Dispatch, the `OW:260` and `recovery:32-35`
  changes

  The revised row sends `/land-pr update` to every stacked item that is not
  closed for this run, and recovery now does the same for an item found at
  `W13` or `W14`. That stage always ends with `next` `L7` and `status` `ready`
  (`land-pr/SKILL.md:148`). Scenario 1: B is stacked on A and is `ready` at
  `W9.2` with no pull request; A merges; the update moves B to `L7`, and the
  next tick prints `watch B`. Scenario 2: after a restart, A is `running` at
  `W13` and B is `running` at `L7`; B gets both a restarted watch and an
  update, which sets it `ready` and brings a second watch. The missing guard in
  the row predates this plan, but the plan rewrites the row and adds the second
  trigger.

  **Impact**: B skips the rest of its implementation and is watched without a
  pull request, or two agents or two watches work on one item.

  **Suggestion**: Limit both places to open stacked items that have a pull
  request and whose next step is `L7`, with no step or watch running; stop a
  running watch first. Any other stacked item rebases onto the default branch
  at the start of its next step and keeps its `next`.

- 🟡 **Documentation**: A question answered by deferral stays an open obligation (major)
  **Location**: Phase 4, Section 7: 'Open obligations', with Section 5:
  Deferring an item

  'Open obligations' says that `needs_user` on an item that is not `needs-user`
  or `paused` means the question was not answered: 'Ask it.' The deferral steps
  set the status to `deferred` but never unset `needs_user`, which normally
  only the resumed subagent clears.

  **Impact**: A step returns `needs-user` and the user defers the item, which
  is the main route to a deferral. The record is now `deferred` with
  `needs_user` still set. After any restart, and before the run may finish, the
  coordinator must ask again the question the user has just deferred. The
  finishing rule requires that no obligation is open, so the run cannot close
  as written.

  **Suggestion**: Have step 4 of the deferral unset `needs_user` once the
  status is set, since the journal entry already holds what was left open.
  Alternatively, exclude `deferred` items from that bullet.

- 🟡 **Documentation**: Two passages pause an item without waiting for its running step (major)
  **Location**: Phase 4, Section 5: Deferring an item (step 5), and Phase 6,
  first bullet

  Step 4 of the deferral handles a running step with `deferring` and waits for
  its return. Two other passages set an item `paused` and dispatch a second
  subagent with no such condition. Step 5 does it to a dependent that must be
  unstacked. Phase 6, inserted before step 4, does it to the item being
  deferred. A step ends by setting its item's status, normally to `ready`.

  **Impact**: The user defers an item while its `W9.2` runs. Phase 6 sets it
  `paused` and dispatches the file's pull request. `W9.2` returns, overwrites
  `paused` with `ready`, and the next tick dispatches `W9.3` on an item the
  user deferred. In the unstacking case, two agents also work in one workspace,
  one of them rebasing it.

  **Suggestion**: Make 'set `deferring` if a step is running, and let it
  return' a step of its own before Phase 6's insertion. Begin step 5 with 'Once
  no step of the dependent is running'.

- 🟡 **Documentation**: An approved pull request returns to the approval step (major)
  **Location**: Phase 3, Section 3: Checkpoints and approvals (section 5's
  'Approval')

  Phase 3 has `land-pr` write the approval question and set the item `paused`.
  After the answer the coordinator 'lets the item continue', which sets it
  `ready` at `L7`. The tick then prints `watch <key>`, and section 5 of `OW`
  starts at step 1, 'Approval': set the item `paused` and wait for the user's
  approval. The plan changes only which file that step reads, not when it
  applies.

  **Impact**: At level 3, the user approves the pull request, the next tick
  prints `watch`, and the text tells the coordinator to pause and ask again. If
  it again lets the item continue, the loop repeats. After a compaction nothing
  in the item's record shows that approval was given; only the journal does.

  **Suggestion**: Say in section 5 that approval is asked for when `prepare`
  returns, and that a `watch` line for an approved item goes straight to step
  2. Record the approval in the item's record, for example
  `items/<key>/approved`, so that a fresh context can tell.

- 🟡 **Compatibility**: A step dispatched before the change can pass its checkpoint without the user's go-ahead (major)
  **Location**: Phase 3, Section 3: Where the coordinator gets its target
  summary (Checkpoints and approvals); Phase 4, Section 6: The coordinator
  (Result table, done)

  Today the subagent returns `done` with status `ready`, and the coordinator
  sets the item `paused` when the authority block called for a checkpoint. The
  plan moves that duty to the subagent, which sets `paused` and names the
  question in `needs-user:`. The new `done` row acts on `needs-user:` and
  assumes that a checkpoint has already paused the item. The plan does not say
  what the coordinator does when a checkpoint was due but the subagent did not
  pause.

  **Impact**: Take a level 3 run whose plan review (`W8`) was dispatched under
  the old text. It returns `done`, `ready` and `needs-user: none` after the
  change lands. The next tick re-invokes the coordinator with the new text,
  sees nothing to ask, and dispatches `W9.1`, so implementation starts without
  the user approving the plan. The same happens at every step of a level 5
  item, and whenever a subagent omits the new duty.

  **Suggestion**: Keep the coordinator's check as a fallback in the `done` row:
  if the brief called for a checkpoint and the item is not `paused`, set it
  `paused` before any tick. If no questions file holds the go-ahead, dispatch
  'Preparing a decision'. The same fallback serves an item already `paused` at
  a checkpoint in an old run, which has no question on file.

- 🟡 **Safety**: Phase 6 pauses the item before `deferring` is set, so a running step can undo the pause (major)
  **Location**: Phase 6, Changes Required (insertion before step 4 of
  "Deferring an item")

  Phase 6 inserts its work before step 4: set the item `paused` with
  `paused_for` `deferral`, and wait for the file's pull request to merge. The
  rule for a running step, the `deferring` field, is inside step 4 and so comes
  later. A step that is still running writes its own status when it returns,
  which replaces `paused` with `ready`. The same happens when a draft item
  first runs `W1.1`, which ends by setting `ready` or `blocked`.

  **Impact**: The user defers an added item during `W9.2`. The coordinator sets
  `paused` and dispatches the file's pull request. `W9.2` returns and sets
  `ready`, and the next tick dispatches `W9.3`. The item the user deferred
  keeps advancing, and under merge authority it can merge while the small pull
  request waits for CI. Separately, after a compaction the rule "an item …
  deferred there and not in the state file is recorded now" could set
  `deferred` before the file has landed.

  **Suggestion**: Set `items/<key>/deferring` for every deferral right after
  the journal entry (step 2), and unset it only once the status is `deferred`.
  State that an item with `deferring` is never dispatched or watched, except
  for `W1.1` and its `deferral_pr`. Let a running step return before setting
  `paused`. Have "Open obligations" resume the deferral at the step it had
  reached, including the file's pull request.

- 🟡 **Safety**: Recovery may restart a deferred item's watch before it looks for the deferral (major)
  **Location**: Phase 4, Section 7: Open obligations; Section 5, steps 2 to 4

  "Open obligations" is used "before the first tick". Restarting watches is not
  a tick: `recovery-and-hand-over.md`, "After a restart", tells the coordinator
  to restart the watch of every `running` item at `L7`, and the plan does not
  say which comes first. An item deferred during its watch is still `running`
  at `L7` until step 4, and `deferring` is set only when a step is running.

  **Impact**: The user defers an item at `L7`. The coordinator journals it,
  stops the watch and is then interrupted. The new session follows "After a
  restart" in order and restarts the watch with `--merge`. If the checks have
  passed, the first poll merges the pull request, before the journal comparison
  finds the deferral.

  **Suggestion**: Say that "Open obligations" comes before any agent is
  resumed, any watch is restarted and any tick is run. Setting `deferring`
  before the watch is stopped, and having the watch restart skip items that
  carry it, gives a second barrier that does not depend on reading the journal.

- 🟡 **Safety**: In a stack of three, the deferred commits can still reach the default branch through the top item (major)
  **Location**: Phase 4, Section 5: Deferring an item (step 5) and "Unstacking
  an item"

  Only a dependent "stacked on the deferred item" is unstacked. With A, B
  stacked on A, and C stacked on B, deferring A unstacks B and leaves C alone.
  C's branch still holds A's commits and B's old ones. When B lands, `/land-pr
  update` rebases C's branch onto the default branch. A's commits are not
  there, so an ordinary rebase of the branch replays them as part of C.

  **Impact**: The user defers A and keeps B and C. B lands cleanly. C's update
  then carries A's unfinished commits into C's pull request, and under merge
  authority they merge, although the user deferred A. The run reports A as
  `deferred`.

  **Suggestion**: Make unstacking cover every open item above the deferred one.
  After B is moved, move only C's own commits onto B's new branch, and so on up
  the stack, holding each item `paused` until its turn is done. Have the brief
  end by checking that the branch holds no commit of the deferred item.

- 🟡 **Safety**: Unstacking can start in a workspace where the dependent's own step is still running (major)
  **Location**: Phase 4, Section 5: Deferring an item (step 5) and "Unstacking
  an item"

  Step 4 says to let a running step of the deferred item return first. Step 5
  has no such rule for the dependent: it sets the dependent `paused` and
  dispatches "Unstacking an item" in its item workspace. A stacked item often
  has a step running, since starting early is the purpose of stacking.

  **Impact**: B is stacked on A and is in the middle of `W9.2` when the user
  defers A. The unstacking agent rewrites B's commits while the implementing
  agent is editing and committing in the same workspace, so work can be lost or
  committed on the wrong base. When `W9.2` returns, it also replaces `paused`
  with `ready`.

  **Suggestion**: Add to step 5: let a running step of the dependent return
  before setting `paused` and dispatching the unstacking. The dependent cannot
  start another step after preparation meanwhile, because its base is
  `deferred`; hold a preparation step too.

- 🔵 **Architecture**: The tick does not know about `deferring` (minor)
  **Location**: Phase 4, Section 5: Deferring an item, step 4

  The plan tells the coordinator to set `deferred` after the running step
  returns and before any tick. But a step writes `status` `ready` to the state
  file before its result block arrives, and a tick can be triggered in between
  by another item. `run_state.py` ignores `deferring`.

  **Impact**: In that short window the tick can print `dispatch` or `watch` for
  an item the user has deferred. After `L6` that is a watch that may merge it,
  which Phase 4's own manual check says must never happen.

  **Suggestion**: Make `_may_advance` return false for an item with `deferring`
  set, with one red test. The rule then no longer depends on the coordinator's
  timing.

- 🔵 **Architecture**: The recovery from L1's draft refusal names a step nobody dispatches (minor)
  **Location**: Phase 2, Section 8: Briefs, templates and other skills (LP L1)

  After `L1` refuses a draft ID, the coordinator sets `next` to `W1.1` and
  'then back to `L1`'. The dispatch list has no route for `L1`: landing
  preparation is dispatched as `W12`. `W1.1` also ends by setting `next` to the
  following step of the item's step plan.

  **Impact**: A tick would print `dispatch <key> L1`, which the dispatch list
  does not cover. If the coordinator does not correct `next` before the next
  tick, the item starts again at its first preparation step.

  **Suggestion**: Say `W12` instead of `L1`, and say that the coordinator sets
  it when `W1.1` returns, before it ticks.

- 🔵 **Code Quality**: A dependency given by draft ID holds at first, then silently stops holding (minor)
  **Location**: Phase 2, Section 2: _item_named

  `_item_named` matches a name against the record key or the current
  `work_item`. A draft ID therefore resolves until `W1.1` replaces `work_item`
  with the tracker key, and after that it matches nothing and counts as outside
  the run. `scheduling.md` forbids draft IDs in `depends_on`, but the
  coordinator builds the graph from `blocked_by`, which can hold a draft ID for
  an item that is still a draft.

  **Impact**: Take `depends_on ["draft-8nw3ds"]` for the record `new-1`. The
  dependent is held correctly while `new-1` is a draft. Once `W1.1` records
  `PP-1200`, the next tick can dispatch the dependent at `W5` before `new-1`
  lands, with no message. The mistake is hard to spot because the entry worked
  at first.

  **Suggestion**: Since a draft ID is never a valid dependency name, make
  `_released` hold an item whose dependency starts with `draft-` and matches no
  record, and add a red test for a dependency whose `work_item` moves from the
  draft ID to the tracker key. If you prefer prose only, have `scheduling.md`
  say to translate each `blocked_by` ID to its record key when the item is
  recorded.

- 🔵 **Code Quality**: The fields that hold open obligations are not defined in the glossary (minor)
  **Location**: Phase 4, Sections 1, 3, 5, 7 and 8: split_off, proposals and
  deferring

  Phase 4 adds three record fields, `split_off`, `proposals/{step}` and
  `deferring`, and a run may not finish while any of them stands. Each is
  introduced in a different document, and Phase 4's glossary changes mention
  neither the fields nor the term "open obligation". `contributing.md` says to
  add a term to the glossary before using it anywhere else. The glossary's
  `finished` also still means only that every item is settled or deferred.

  **Impact**: The report can print `finished` while a landed item holds an
  unanswered proposal, because settled items get no line of their own and the
  script does not read these fields. Only the prose in "Finishing the run"
  stops the coordinator from closing. A maintainer who changes or adds such a
  field has to find every place that sets, reads and clears it.

  **Suggestion**: Add one glossary entry, "Open obligation", that lists the
  fields with who sets and who clears each, and says that a `finished` flow
  state does not close the run while one is open. Let `recovery` and "Finishing
  the run" refer to it.

- 🔵 **Code Quality**: Permanent recovery rules are added for old runs that may not exist (minor)
  **Location**: Phase 1, Section 3 and Phase 2, Sections 5 and 7: rules for old
  runs

  The revision adds instructions only for state written by the earlier version:
  a landed item at a step before landing "which an old run may hold", an item
  `running` at `L7` "from an old run", and a brief "written before this
  change". PP-1109 says the skills landed without an end-to-end run, and
  PP-1103, the first trial, comes after this item. The plan's Migration Notes
  still say "None".

  **Impact**: If no old run exists, these branches are never used, yet every
  restart loads them and every later editor must keep them consistent. Nothing
  says when they can be removed.

  **Suggestion**: Check whether any unfinished run exists under
  `.accelerator/state/orchestration/`. If none does, drop the rules that serve
  only old runs and keep those that also cover an interruption in a new run. If
  one does, list the rules under Migration Notes with the condition for
  removing them.

- 🔵 **Test Coverage**: The stacking part of the 'either name' test is red only with a mixed fixture (minor)
  **Location**: Phase 2, Section 2: The explicit preparation set, and
  dependencies by either name (test table)

  The red row says a dependency, a stacking base and a wait's item given by
  work-item ID count as that record. For the stacking base, the obvious fixture
  gives both `depends_on` and `stacked_on` as `PP-1200`, with a running base
  that has a pull request. Today's code treats that dependency as outside the
  run and dispatches the item, which is also the expected result, so that case
  passes before the change.

  **Impact**: The stacking case would prove nothing. An implementation that
  resolves `depends_on` but still compares `stacked_on` as plain text would
  pass, yet it would hold a stacked item whose two fields use different names.

  **Suggestion**: State the fixture: `depends_on` holds the record key `new-1`
  and `stacked_on` holds `PP-1200`, with a running base that has a pull
  request. Today that item is held; after the change it is dispatched. Write
  the dependency, stacking and wait cases as three separate tests, so that each
  is seen to fail.

- 🔵 **Test Coverage**: No tick test covers a work-item ID stored as a number (minor)
  **Location**: Phase 2, Section 2: `_item_named`

  `_item_named` compares `str(i.get("work_item"))` with the name, because
  `run_state.py set` stores an ID such as `1235` as a number. The report has a
  test for a number-valued `work_item`, but the tick's table has none. Every
  planned tick test would still pass if the `str` were removed.

  **Impact**: Under a numeric ID pattern, a dependent with `depends_on:
  ["1235"]` on the record `new-1` would be released before that item lands,
  with no message. That silent release is the fault this lookup was added to
  prevent.

  **Suggestion**: Run the dependency case for both a text ID (`PP-1200`) and a
  number (`1235`).

- 🔵 **Correctness**: The journal comparison can defer an item again after it landed or was taken back (minor)
  **Location**: Phase 4, Section 7: Open obligations, the journal comparison

  Recovery records any item "deferred there and not in the state file". Because
  the journal is now written first, two legitimate states look like that: the
  pull request merged before the watch was stopped (step 3 then says the item
  is landed), and the user later took the item back, which is a second entry.

  **Impact**: Read literally, recovery sets a landed or returned item to
  `deferred`, which holds its dependents or drops work the user wanted.

  **Suggestion**: Say that the latest entry about an item counts and that a
  settled item is never set to `deferred`. In step 3, append an entry when the
  item turned out to have merged.

- 🔵 **Correctness**: After an `L1` refusal, the way back to landing is not recorded and names a step the tick cannot dispatch (minor)
  **Location**: Phase 2, Section 8: `LP` `L1`

  The coordinator sets `next` to `W1.1` "and then back to `L1`". But `W1.1`
  sets `next` to the following step in the plan, so the item comes back `ready`
  at `W2`, `W3` or `W4`, and a stateless tick dispatches that. `L1` is also not
  a dispatched step: landing is dispatched as `W12`.

  **Impact**: The item repeats its preparation, research and plan after it was
  already implemented.

  **Suggestion**: Use `W12`. Have the brief of this `W1.1` name the step to set
  as `next`, so that the return does not depend on the coordinator's memory.

- 🔵 **Correctness**: The approval before the watch can be asked twice (minor)
  **Location**: Phase 3, Section 3: Checkpoints and approvals

  `land-pr` now sets the item `paused` with the approval question, and the
  go-ahead makes it `ready` at `L7`. The next tick prints `watch <key>`, and
  section 5's first point, "Approval", again sets the item `paused` and asks.
  The state file does not show that approval was given; only the journal does.

  **Impact**: At level 3 and above, or with PR review, the user may be asked
  again for the same approval, most likely after a compaction.

  **Suggestion**: Keep one place. For example, let "Approval" happen on the
  `paused` result, record it as a plain field such as `items/<key>/approved
  true`, and have section 5 ask only when it is missing. Have `update` and
  `repair` unset it if a changed branch needs a new approval.

- 🔵 **Correctness**: A stale `split_off` folder can make a promoted item look unrecorded (minor)
  **Location**: Phase 4, Sections 3 and 7: `split_off`

  Recovery records "each item in that folder that has no record", and matches
  by the draft ID in the file name. Once `W1.1` has run, the record's
  `work_item` holds the tracker key, so the draft ID matches nothing. This
  needs `split_off` to be still set after a tick has dispatched `W1.1`, for
  example when the coordinator ticks before it unsets the field.

  **Impact**: The item would be recorded a second time and synced from the
  unchanged draft file, which creates a second issue.

  **Suggestion**: Say that `split_off` is unset before the next tick. Or keep
  the file's path on the new record and match by that.

- 🔵 **Documentation**: The recovery from a refused draft names a step the coordinator cannot dispatch (minor)
  **Location**: Phase 2, Section 8: `LP` L1

  After `L1` refuses a draft, the coordinator sets `next` to `W1.1` 'and then
  back to `L1`'. The dispatch list maps `W12`, not `L1`, to `/land-pr prepare`.
  The text also does not say to set the status from `needs-user` to `ready`,
  and the plan places it with `land-pr`, which the coordinator does not load.

  **Impact**: A tick prints `dispatch <key> L1`, for which `OW` has no rule. If
  the status is left as it was, the tick prints nothing for the item.

  **Suggestion**: Write 'then back to `W12`', add the status change, and name
  the coordinator document that holds the instruction, such as `scheduling.md`.

- 🔵 **Documentation**: Unclear whether a proposal also sets `needs_user` (minor)
  **Location**: Phase 4, Section 8 (AWI:204-205) and Section 6 (`done` row)

  A proposal is written to the questions file, and `AWI`'s 'The questions file'
  section tells the subagent to set `needs_user` and `questions` for every
  round it writes. The new text adds a `proposals/{step}` field and says the
  coordinator 'unsets it'. It does not say whether `needs_user` is set too, or
  who clears it.

  **Impact**: A subagent that follows both passages sets both fields, and the
  coordinator unsets one. 'Open obligations' then finds `needs_user` on a
  `ready` item and puts an answered proposal to the user again.

  **Suggestion**: State that a proposal sets only
  `items/{item}/proposals/{step}` and never `needs_user`, and name the field in
  the `done` row instead of 'it'.

- 🔵 **Compatibility**: An old item waiting for the user's merge is repaired only on a resume, not on a tick (minor)
  **Location**: Phase 2, Section 6: Scheduling (Releasing a wait) and Section
  7: The coordinator (recovery)

  In a run started under the old text, an item that waits for the user to merge
  is `running` at `L7` with a wait. The plan sets such an item `blocked` in the
  recovery steps. An uninterrupted session never runs those steps, but each
  `/orchestrate-work tick` loads the new release rule. That rule only removes
  the wait when the item is not `blocked`.

  **Impact**: When the user merges, the wait is removed and the item stays
  `running` with no watch. It holds a parallelism slot and its dependents until
  a restart, compaction or hand-over restarts the watch.

  **Suggestion**: Add one case to 'Releasing a wait': if the item is `running`
  at `L7` and has no live watch, let it continue. Alternatively, say in the
  Migration Notes, which now read 'None', that a run open across the change
  must be resumed once with `/orchestrate-work resume <run-id>`.

- 🔵 **Compatibility**: The ID clash check does not cover items created at W1 (minor)
  **Location**: Phase 4, Section 2: Adding an item; Phase 2, Section 4: The
  pipeline (W1 Create)

  'Adding an item' checks for another record with the same ID when the record
  is made. An item to be created has no ID then: `W1` allocates it later and
  writes `work_item` itself. Under a pattern such as `{number:04d}`,
  `accelerator work id next` looks only at the files in the current workspace,
  so two `W1` steps running in parallel can both record 0043. The allocation
  limit exists today, but the new lookup by `work_item` adds an ambiguity: a
  dependency written as 0043 resolves to whichever record comes first.

  **Impact**: Two different work items with the same ID can reach the default
  branch. The run-local record keys prevent any loss of run state, and
  repositories that use `{tracker}` are not affected.

  **Suggestion**: Have the coordinator repeat the clash check when a `W1`
  result arrives, before the item's next step, or run `W1` steps one at a time
  under any pattern other than `{tracker}` and pass the IDs already used in the
  run in the brief.

- 🔵 **Safety**: An interrupted unstacking leaves a `paused` item with no recorded reason (minor)
  **Location**: Phase 4, Section 7: Open obligations

  During "Unstacking an item" the dependent is `paused`, the brief changes no
  state, and nothing records why. "Open obligations" has no entry for it, and
  recovery gives resume agents only to `running` items.

  **Impact**: After an interruption the report says the item needs the user,
  but there is no question to answer, so the item stalls. A coordinator that
  simply lets it continue leaves it held at `W5` or later, because it is still
  stacked on a deferred item. This fails safe but can halt an unattended run.

  **Suggestion**: Set `items/<key>/paused_for` to `unstacking`, and add it to
  "Open obligations": inspect the branch, finish the unstacking, then unset
  `stacked_on` and change `depends_on`.

- 🔵 **Test Coverage**: The glossary's 'Questions file' entry is missing from the reference test (suggestion)
  **Location**: Phase 3, Section 5: Document tests

  The acceptance criterion on decision framing also requires the glossary's
  'Questions file' entry to refer to the protocol and restate none of its
  elements. The plan rewrites that entry, but the section test does not list
  it, and the 'trade-off' test allows the whole of `glossary.md`.

  **Impact**: The entry's old list of context, options, trade-offs and
  recommendation could stay or return without failing any document test.

  **Suggestion**: Add the 'Questions file' entry to the section test: it
  contains 'decision protocol' and does not contain 'trade-off'. Both checks
  fail on today's text.

### Assessment

All but five of the 64 first-pass findings are resolved. The new major findings
are fourteen, seven after merging: a question answered by deferral stays open;
a landing update reaches a stacked item with no pull request; unstacking
collides with a running step, cannot be recovered and leaves deferred commits
higher in the stack; the deferral's pull request starts before the item is
protected; recovery restarts a watch before it looks for a deferral; an
approval is asked for twice; and a step dispatched before the change can pass
its checkpoint.

All but two concern deferral or stacking. The plan now answers those with one
mechanism, a hold that the tick respects, and reads the need for a rebase from
`stacked_on` instead of dispatching an update on every merge. All seven are
fixed, and so are the minor findings. A constant that lists the statuses was
declined: only tests would use it.

## Re-Review (Pass 3) — 2026-12-30T03:37:05+00:00

**Verdict:** REVISE

### Previously Identified Issues

- ✅ **Architecture**: Updating stacked items sends an unfinished item straight to its watch — Resolved
- 🟡 **Architecture**: Unstacking ignores a dependent's running step and cannot be recovered — Partially resolved
  In a live session the dependent is held, its step returns first, and the hold
  records the owed work. After a restart, a held item still marked `running` is
  not handled; see the second finding.
- ✅ **Architecture**: Phase 6 pauses the item before its running step has returned — Resolved
- ✅ **Architecture**: The tick does not know about `deferring` — Resolved
- ✅ **Architecture**: The recovery from L1's draft refusal names a step nobody dispatches — Resolved
- ✅ **Correctness**: Deferring a `needs-user` item leaves an open obligation that blocks the finish — Resolved
- 🟡 **Correctness**: Unstacking can collide with the dependent's running step, and an interruption strands it — Partially resolved
  Holding the dependent, letting its step return and unsetting `on_hold` last
  fix both original scenarios. A restart while the dependent's step was running
  is still unclear; see the minor finding on held items.
- ✅ **Correctness**: The landing update still goes to stacked items with no pull request or with a step running — Resolved
- ✅ **Correctness**: The journal comparison can defer an item again after it landed or was taken back — Resolved
- ✅ **Correctness**: After an `L1` refusal, the way back to landing is not recorded and names a step the tick cannot dispatch — Resolved
- ✅ **Correctness**: The approval before the watch can be asked twice — Resolved
- ✅ **Correctness**: A stale `split_off` folder can make a promoted item look unrecorded — Resolved
- ✅ **Documentation**: A question answered by deferral stays an open obligation — Resolved
- ✅ **Documentation**: Two passages pause an item without waiting for its running step — Resolved
- ✅ **Documentation**: An approved pull request returns to the approval step — Resolved
- ✅ **Documentation**: The recovery from a refused draft names a step the coordinator cannot dispatch — Resolved
- ✅ **Documentation**: Unclear whether a proposal also sets `needs_user` — Resolved
- ✅ **Compatibility**: A step dispatched before the change can pass its checkpoint without the user's go-ahead — Resolved
- ✅ **Compatibility**: An old item waiting for the user's merge is repaired only on a resume, not on a tick — Resolved
- ✅ **Compatibility**: The ID clash check does not cover items created at W1 — Resolved
- ✅ **Safety**: Phase 6 pauses the item before `deferring` is set, so a running step can undo the pause — Resolved
- ✅ **Safety**: Recovery may restart a deferred item's watch before it looks for the deferral — Resolved
- ✅ **Safety**: In a stack of three, the deferred commits can still reach the default branch through the top item — Resolved
- ✅ **Safety**: Unstacking can start in a workspace where the dependent's own step is still running — Resolved
- ✅ **Safety**: An interrupted unstacking leaves a `paused` item with no recorded reason — Resolved

### New Issues Introduced

- 🟡 **Architecture**: The stacking rule misses a base that has moved on from `landed` (major)
  **Location**: Phase 1, Section 3: Dispatch (the `stacked_on` rules for `OW`
  section 5, `AWI` and `LP` prepare)

  The new rules apply 'when `stacked_on` names a landed item'. `landed` is a
  run item status that a base keeps only until its `W13` is dispatched. After
  that it is `running`, then `ready` for `W14`, and finally `done`. The
  glossary keeps `landed` and `done` apart, so a reader who checks the status
  finds no match in any of those states.

  **Impact**: X merges while Y, stacked on it, is in `W12`. By the time Y
  reaches `L7`, X is `done`. The tick prints `watch Y`, the coordinator sees
  that X is not `landed`, and it starts the watch instead of the update. Y's
  pull request still targets X's old branch, so with merge authority it can
  merge there and Y is recorded as landed without reaching the default branch.
  In the same way, a step of Y dispatched while X is `running` at `W13` skips
  its rebase.

  **Suggestion**: Define the condition once, for example 'its base has merged':
  the base is `landed` or `done`, or its `next` is `W13` or `W14`. Use that
  term in all three places. Also have `LP`'s prepare retarget an existing pull
  request before it unsets `stacked_on`, for a prepare that was interrupted
  after `L1`.

- 🟡 **Architecture**: After a restart, a held item that is still `running` has no safe path (major)
  **Location**: Phase 4, Section 5 (step 4) and Section 7 (Open obligations);
  Phase 1, Section 3 (recovery:32-35)

  'Open obligations' runs 'before it resumes an agent' and sends a held item to
  step 4, which says 'Let a running step of a held item return'. After a
  restart that step's agent is gone, so nothing will return. The recovery rule
  then says 'Every other `running` item whose next step is not `L7` gets a
  resume agent', with no exception for a held item. Only the watch has one.

  **Impact**: X is deferred while Y, stacked on it, runs `W9.2`, and the
  session ends during step 4, which can last as long as that step. The new
  coordinator either waits for a return that never comes, or treats the step as
  over and dispatches 'Unstacking an item'. In the second case the recovery
  rule also gives Y a resume agent, so one agent rebases Y's workspace while
  the other edits and commits in it.

  **Suggestion**: State the case in 'Open obligations'. For an item held for
  `deferral` whose agent is gone, treat the step as returned and dispatch no
  resume agent. For an item held for `unstacking`, dispatch the resume agent
  first and unstack only after it returns. Exclude held items from the general
  resume rule.

- 🟡 **Correctness**: The derived landing update can miss a base that is `done`, or an update that was interrupted (major)
  **Location**: Phase 1, Section 3: Dispatch, the `OW:260` replacement and
  `recovery:32-35`

  Both triggers read: "when `stacked_on` names a landed item". `landed` is a
  run item status that lasts only until `W13` is dispatched, normally in the
  same tick; the base is then `running`, `ready` and finally `done`. Scenario
  1: B is stacked on A and is still at `W9` when A merges; by the time the tick
  prints `watch B`, A is `done`. A coordinator that checks for the status
  `landed` starts the watch without the update. Scenario 2: the update was
  dispatched and B is `running` at `L7` when the session restarts.
  `recovery-and-hand-over.md:35` restarts the watch of every `running` item at
  `L7`, although `stacked_on` is still set and the pull request still targets
  A's branch.

  **Impact**: B is watched without a rebase or a new target. With `--merge` it
  can merge into A's old branch, so B is recorded as landed while its change
  never reaches the default branch.

  **Suggestion**: Write "names a settled item" for the `watch` line. For a
  step, write "names an item that is settled, or whose next step is `W13` or
  `W14`". In recovery, add: "An item `running` at `L7` whose `stacked_on` names
  such an item gets `/land-pr update`, not a watch."

- 🟡 **Correctness**: At level 5, the checkpoint after `W14` leaves the item open for good (major)
  **Location**: Phase 3, Section 3: Checkpoints and approvals; Phase 2, Section
  6: Letting an item continue

  Level 5 has a checkpoint "After every step" (`involvement-levels.md:13`),
  which includes `W14`. `W14` sets the status `done` and `next` `null`. The new
  safeguard then says: "when the brief called for a checkpoint and the item is
  not `paused`, it sets `paused` before any tick". After the go-ahead, "Letting
  an item continue" says to "set the item's status to `blocked` while a wait
  for it stands, and to `ready` otherwise". The item is now `ready` with no
  next step: the tick never dispatches it, and it is not settled.

  **Impact**: Every item at level 5 ends open, holds back its dependents, and
  the run can never be finished. The report shows it as `moving`.

  **Suggestion**: Say that no checkpoint follows `W14`, in the safeguard and in
  `AWI`. As a second guard, add to "Letting an item continue": "An item with no
  next step becomes `done`."

- 🟡 **Documentation**: The landing update is skipped once the base is no longer `landed` (major)
  **Location**: Phase 1, Section 3: Dispatch (the `OW:260` bullets on
  `stacked_on`)

  Both new rules test for one status: 'on a `watch` line: when `stacked_on`
  names a landed item, dispatch `/land-pr update` instead of the watch', and
  'when `stacked_on` names a landed item, rebase the item's branch'. A merged
  base is `landed` only briefly. The next tick makes it `running` at `W13`, and
  it ends as `done`. The glossary keeps `landed` and `done` as separate
  statuses and asks agents to use its terms exactly.

  **Impact**: PP-A merges and reaches `done` while PP-B, stacked on it, is
  still at `W9`. PP-B's later steps find a base that is `done`, not `landed`,
  so none rebases. At `L7` the coordinator starts the watch, because the update
  applies only to a landed base. PP-B's pull request may still target PP-A's
  old branch, so with merge authority it can merge there and never reach the
  default branch. The update on merge that used to prevent this has been
  removed.

  **Suggestion**: Define the condition by the merge and not by one status:
  'when the item `stacked_on` names has merged (it is settled, or `running` at
  `W13` or `W14`)'. Use the same words in `OW`, `AWI` and `LP`.

- 🟡 **Documentation**: The coordinator's documents do not say when a split-off item is recorded (major)
  **Location**: Phase 4, Section 2: Adding an item, and Section 3: `W2` splits

  'Adding an item' says 'For each item agreed: … Record it with `run_state.py
  set …`', with `work_item` 'when it already has an ID'. For a split, the user
  agrees before the parent's `W2` has created anything. The rule that fixes the
  timing, 'The coordinator records every item in the folder and unsets the
  field, before the next tick', appears only under the changes to `steps.md`,
  which the coordinator does not read. The `done` row in `OW` does not mention
  `split_off`.

  **Impact**: The user agrees to a split and the coordinator follows 'Adding an
  item' at once. The record has no ID and no file, so it is dispatched at `W1`
  or `W1.1` while `W2` is still splitting. At `W1` the item is created twice.
  If the coordinator waits instead, the `done` row says only 'Otherwise tick',
  and the new item stays unscheduled until a restart or the end of the run.

  **Suggestion**: Add to 'Adding an item': 'A split-off item is recorded when
  the parent's `W2` returns `done`, from the files in its `split_off` folder;
  until then only the journal entry is written.' Add to the `done` row: 'When
  the record holds `split_off`, add those items before you tick.'

- 🟡 **Compatibility**: A stacked item misses its landing update once its base is `done` (major)
  **Location**: Phase 1, Section 3: Dispatch (the OW:260 change and the
  stacked_on rules)

  The plan stops dispatching `/land-pr update` when a base merges and derives
  the need later. The failing text is: "on a `watch` line: when `stacked_on`
  names a landed item, dispatch `/land-pr update` instead of the watch", and
  for `AWI` and `LP`'s prepare stage, "when `stacked_on` names a landed item,
  rebase the item's branch". In the glossary `landed` is one run item status,
  distinct from `done`, and the coordinator is told to use its terms exactly. A
  base stays `landed` only until its `W13` is dispatched, usually in the next
  tick; it is then `running` and ends as `done`.

  **Impact**: Item B is stacked on A and is `running` at `W9.1` when A merges.
  A runs its short `W13` and `W14` and becomes `done` while B is still
  implementing. At B's next step, and later at its `watch` line, `stacked_on`
  names a `done` item, so read as written neither rule applies. B is never
  rebased onto the default branch, and its pull request is watched while it may
  still target A's merged branch, so a merge can put B's change there instead
  of on the default branch. Today the update is dispatched at the merge itself,
  so this is a regression, and it also affects stacked items in a run that is
  open when the change lands.

  **Suggestion**: Write "names a settled item (`landed` or `done`)" in both
  rules, which matches the condition on which the tick releases a stacked
  item's watch. A base that is `running` at `W13` or `W14` needs no extra case,
  because the tick holds the watch until that base is settled and the check at
  the `watch` line then catches it.

- 🟡 **Safety**: The update of a stacked item is tied to a "landed" base, but the base is often `done` when the watch is released (major)
  **Location**: Phase 1, Section 3: Dispatch (`OW` section 5, on a `watch`
  line)

  The text that fails: "when `stacked_on` names a landed item, dispatch
  `/land-pr update` instead of the watch." `landed` is one run item status and
  `done` is another; the glossary's word for both is *settled*. The tick
  releases a stacked item's watch when its base is *settled*. While the base
  runs `W13` and `W14` it is `running` or `ready`, which holds the dependent,
  so the watch is often released only when the base is `done`.

  **Impact**: With a parallelism budget of 1, A lands and the tick dispatches
  A's `W13`, then its `W14`. A becomes `done`, and the tick prints `watch` for
  B, which is stacked on A. Read as a status check, the condition is false, so
  the watch starts on a pull request that still targets A's old branch. That
  branch normally requires no checks, so the watch merges at once. B is
  recorded `landed` and the run finishes without B's change on the default
  branch.

  **Suggestion**: Say "when the item `stacked_on` names is settled (`landed` or
  `done`)" in both places. As a second barrier, have the coordinator start a
  watch with `--merge` only when `stacked_on` is unset.

- 🟡 **Safety**: A resumed `prepare` can unset `stacked_on` without retargeting the open pull request (major)
  **Location**: Phase 1, Section 3: Dispatch (`AWI` and `LP`'s "prepare")

  The text that fails: "`AWI` and `LP`'s "prepare", before the step's own work:
  when `stacked_on` names a landed item, rebase the item's branch onto the
  latest default branch", followed by "Both unset `stacked_on` when the rebase
  is done and pushed". Only `/land-pr update` retargets a pull request.
  `prepare` can already have raised one at `L1`, against the lower branch,
  before it stops at `L4` or `L5`.

  **Impact**: B's `prepare` raises its pull request against A's branch and
  returns `needs-user` at `L5`. A lands. The user answers, and `prepare` is
  resumed or dispatched again: it rebases, pushes and unsets `stacked_on`. At
  `L7` nothing says that B was stacked, so no update runs. Unless the forge
  deletes merged branches and retargets by itself, the watch merges B into A's
  old branch, and B is recorded `landed`.

  **Suggestion**: Add "and retarget the pull request to the default branch, if
  there is one" to the rebase in `prepare`, and make a confirmed retarget a
  condition for unsetting `stacked_on`.

- 🟡 **Safety**: An approval survives an unstacking that changes the approved code (major)
  **Location**: Phase 3, Section 3 (`approved`) and Phase 4, Section 5, step 6
  (Unstacking)

  The text that fails: "`/land-pr update` and `repair` unset it when they
  change the item's own code or documents". Unstacking also changes the branch,
  but its brief says "It changes no state", and step 6 does not mention
  `approved`. The user can already have approved a stacked item, because its
  go-ahead comes at the end of `prepare`, while its watch still waits for the
  base.

  **Impact**: PR review was chosen. The user approves B's pull request while B
  waits for A, then defers A and keeps B. Unstacking takes A's commits away and
  resolves the conflicts, so B's code differs from what the user reviewed.
  `on_hold` is unset and `approved` is still `true`, so section 5 skips the
  approval and the watch merges code the user has not seen.

  **Suggestion**: In step 6, have the coordinator unset `approved` for every
  item it unstacks, before it unsets `on_hold`. Section 5 then asks again.

- 🔵 **Architecture**: An item found to have merged during its deferral is not recorded as landed (minor)
  **Location**: Phase 4, Section 5: Deferring an item, step 4

  Step 4 stops the watch and, if the item has merged, says to write a journal
  entry, 'unset `on_hold` and go to step 6'. It does not say to set `next` to
  `W13` and the status to `landed`. The watch that would have led to those
  writes has just been stopped.

  **Impact**: If the merge happens just before the watch is stopped, the item
  stays `running` at `L7` with no watch. It holds a parallelism slot and its
  dependents wait, until a restart starts the watch again.

  **Suggestion**: Add 'handle it as a merged watch (section 5)' before
  `on_hold` is unset, so `next` and the status are written as for any other
  merge.

- 🔵 **Architecture**: Nothing repeats a held draft's W1.1 once the tracker is back (minor)
  **Location**: Phase 6: Changes Required (an item that still has a draft ID)

  Phase 6 has the coordinator dispatch `W1.1` directly for a held draft,
  because the tick passes over it. If the tracker is unreachable, `W1.1`
  returns `blocked` and a tracker wait is added. When that wait ends,
  'Releasing a wait' sets the item `ready` and removes the wait, but the tick
  still skips the item because it is on hold.

  **Impact**: After a short tracker outage the deferral stops with nothing to
  prompt the next action. The run stays open until a restart reads the open
  obligations again.

  **Suggestion**: Add to 'Releasing a wait': when the item is on hold, go on
  with 'Deferring an item' at step 4 instead of leaving the item to the tick.
  This applies if Q3 confirms the recommended option.

- 🔵 **Correctness**: Recovery of a held item does not say what to do when its agent is gone, or still live (minor)
  **Location**: Phase 4, Sections 5 and 7: Deferring an item, Open obligations
  (`on_hold`)

  "Open obligations" goes on "at step 4", which says "Let a running step of a
  held item return", and it runs before any agent is resumed. (1) After a
  restart, a dependent held for `unstacking` may be `running` with its agent
  gone. If the coordinator goes on to step 6, the general rule later gives the
  same item a resume agent, so two agents share one workspace. (2) After a
  compaction, a live unstacking agent is not recorded on the item, so a second
  one can be dispatched.

  **Impact**: The dependent's branch can be rewritten by two agents at once.

  **Suggestion**: Add to the `on_hold` obligation: "If the agent of its running
  step is gone, an item to defer needs no new one; an item to unstack gets its
  resume agent first, and is unstacked when that returns." Record the
  unstacking agent's id in `items/<key>/agent`, and check that it has ended
  before dispatching another.

- 🔵 **Correctness**: Nothing prompts the coordinator to go on with a held item (minor)
  **Location**: Phase 4, Sections 5 and 6: Deferring an item, the coordinator's
  result table

  The tick prints nothing for a held item, and the result table's `done` row
  still ends in "Otherwise tick". So after a held item's step returns, or after
  its wait is released, only the conversation's memory says that a deferral or
  an unstacking is in progress. In Phase 6, a draft whose tracker wait ends
  becomes `ready` but stays held, and no line asks for its `W1.1`. The report
  counts a held `ready` item as in hand, so the flow state can read `moving`.

  **Impact**: A deferral can stop halfway until the next restart or the finish
  check, with a report that shows nothing wrong.

  **Suggestion**: Add one sentence to the result table and to "Releasing a
  wait": "If the item is on hold, go on with 'Deferring an item' at step 4."
  Consider having the tick print `held <key> <reason>`, with a red test.

- 🔵 **Correctness**: The re-plan of an unstacked dependent is not recorded before the deferral closes (minor)
  **Location**: Phase 4, Section 5: Deferring an item, steps 2, 5 and 6

  Step 5 unsets the deferred item's `on_hold`, and step 6 then re-plans the
  dependents. A dependent that is not stacked carries no hold, and the journal
  entry of step 2 does not list what the user decided about dependents. If the
  session stops between the two steps, no obligation is open and nothing says
  how to re-plan.

  **Impact**: The dependent stays `ready` at `W5` behind a deferred item for
  good, and the report shows it as in hand.

  **Suggestion**: Have step 2's entry name each dependent and the user's
  decision on it, and unset the deferred item's `on_hold` only after step 6.

- 🔵 **Correctness**: An item found merged during its deferral is not actually set `landed` (minor)
  **Location**: Phase 4, Section 5: Deferring an item, step 4

  Step 4 stops the watch and says that a merged item "is landed, not deferred:
  say so in a new journal entry, unset `on_hold` and go to step 6". It names no
  state change. The item was `running` at `L7`, and its watch, whose `merged`
  line would have led to the `landed` status, has been stopped.

  **Impact**: The item can stay `running` at `L7` without a watch, holding
  budget and its dependents until a restart.

  **Suggestion**: Say "set `next` to `W13` (or `W14`), then the status
  `landed`" before unsetting `on_hold`. Its dependents then need no re-plan:
  unset their `on_hold` and leave the rebase to the stacking rules.

- 🔵 **Safety**: An interruption between the deferral and the re-planning loses an unstacked dependent's re-plan (minor)
  **Location**: Phase 4, Section 5: Deferring an item (steps 5 and 6)

  Step 5 unsets the deferred item's `on_hold` before step 6 re-plans the
  dependents. Stacked dependents have their own hold, but a dependent that is
  not stacked has no marker. The journal comparison looks only for agreed items
  and deferrals, not for changed dependencies.

  **Impact**: After a compaction between the two steps, the dependent keeps a
  `deferred` dependency and is held at `W5` for good. Its status is `ready`, so
  the report can say `moving` while nothing moves. This fails safe, but an
  unattended run stalls without saying so.

  **Suggestion**: Unset the deferred item's `on_hold` after step 6. Recovery
  then resumes the whole deferral, and repeating the earlier steps does no
  harm.

- 🔵 **Safety**: An item found to have merged is not given the status `landed` (minor)
  **Location**: Phase 4, Section 5: Deferring an item (step 4)

  Step 4 stops the watch and then says that a merged item "is landed, not
  deferred: say so in a new journal entry, unset `on_hold` and go to step 6".
  The watch was stopped, so its exit status never triggers the row that sets
  `next` and `landed`, and step 4 names no command for it.

  **Impact**: The item stays `running` at `L7` with no watch. It holds a
  parallelism slot and its dependents until a restart starts the watch again.

  **Suggestion**: Add: set `next` to `W13` (or `W14`) and then the status
  `landed`, as after a watch that merged, before `on_hold` is unset.

- 🔵 **Documentation**: 'That file' lost its antecedent when the approval bullet was inserted (suggestion)
  **Location**: Phase 3, Section 3: 'An approval is asked for once'

  The sentence '`OW:224` and section 5's "Approval" then read that file instead
  of showing a one-line summary and paths' now ends the bullet on `approved`,
  which names no file. It belongs to the previous bullet, on the step's
  questions file.

  **Impact**: The implementer has to work out which file is meant, and may miss
  that `OW:224` must change for checkpoints as well as approvals.

  **Suggestion**: Move the sentence back to the end of 'Checkpoints and
  approvals' and write 'the step's questions file'.

### Assessment

All but two of the second-pass findings are resolved, and those two are partly
resolved. The hold closes the deferral scenarios. The new major findings are
ten, six after merging. All five lenses found the same slip in the new stacking
rule: it tests for a `landed` base, a status that lasts for one tick, where it
must ask whether the base has merged. The others are: a resumed `prepare` does
not retarget the pull request; an approval survives an unstacking; a held item
whose agent is gone after a restart has no safe path; at level 5 the checkpoint
after `W14` reopens a finished item; and the coordinator's documents do not say
when a split-off item is recorded.

Each needs a sentence, and all are fixed. The glossary now defines a merged
base once, and the tick prints a line for each held item, so that a deferral
cannot stop halfway without notice. The minor findings are fixed too.

## Re-Review (Pass 4) — 2026-12-30T03:38:45+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- ✅ **Architecture**: The stacking rule misses a base that has moved on from `landed` — Resolved
- ✅ **Architecture**: After a restart, a held item that is still `running` has no safe path — Resolved
- ✅ **Architecture**: An item found to have merged during its deferral is not recorded as landed — Resolved
- ✅ **Architecture**: Nothing repeats a held draft's W1.1 once the tracker is back — Resolved
- ✅ **Correctness**: The derived landing update can miss a base that is `done`, or an update that was interrupted — Resolved
- ✅ **Correctness**: At level 5, the checkpoint after `W14` leaves the item open for good — Resolved
- ✅ **Correctness**: Recovery of a held item does not say what to do when its agent is gone, or still live — Resolved
- ✅ **Correctness**: Nothing prompts the coordinator to go on with a held item — Resolved
- ✅ **Correctness**: The re-plan of an unstacked dependent is not recorded before the deferral closes — Resolved
- ✅ **Correctness**: An item found merged during its deferral is not actually set `landed` — Resolved
- ✅ **Documentation**: The landing update is skipped once the base is no longer `landed` — Resolved
- ✅ **Documentation**: The coordinator's documents do not say when a split-off item is recorded — Resolved
- ✅ **Documentation**: 'That file' lost its antecedent when the approval bullet was inserted — Resolved
- ✅ **Compatibility**: A stacked item misses its landing update once its base is `done` — Resolved
- ✅ **Safety**: The update of a stacked item is tied to a "landed" base, but the base is often `done` when the watch is released — Resolved
- ✅ **Safety**: A resumed `prepare` can unset `stacked_on` without retargeting the open pull request — Resolved
- ✅ **Safety**: An approval survives an unstacking that changes the approved code — Resolved
- ✅ **Safety**: An interruption between the deferral and the re-planning loses an unstacked dependent's re-plan — Resolved
- ✅ **Safety**: An item found to have merged is not given the status `landed` — Resolved

### New Issues Introduced

- 🟡 **Documentation**: The `held` line restarts work that is waiting for the user or the tracker (major)
  **Location**: Phase 4, Section 6: The coordinator (the `held` line), with
  Section 5, step 6, and Phase 6

  The new rule reads: '`held <key> <reason>` — go on with "Deferring an item"
  at step 4, unless an agent or a watch is still at work on it.' The tick
  prints this line every time while the item is held. A held item can also be
  waiting for something that is neither an agent nor a watch, such as the
  user's answer after 'If the commits cannot be separated, the user decides
  again'. In Phase 6 it can be waiting for the tracker or for the user's merge.

  **Impact**: 'Unstacking an item' returns `needs-user` because the commits
  cannot be separated, and the coordinator asks the user. Before they answer,
  another item's result causes a tick. It prints `held new-2 unstacking`, no
  agent is at work, so the coordinator goes to step 4 and dispatches the same
  unstacking again. This repeats at every tick, each time with a new subagent
  and the same question. In Phase 6 an unreachable tracker has the same effect
  on the directly dispatched `W1.1`.

  **Suggestion**: Widen the exception: 'unless an agent or a watch is still at
  work on it, a wait for it stands, or a question about it waits for the user'.
  To make the last case readable after a compaction, have the coordinator set
  `needs_user` on the item when it asks, and unset it on the answer.

- 🔵 **Architecture**: The `held` line repeats work that waits for the user (minor)
  **Location**: Phase 4, Section 5 (step 6) and Section 6: The coordinator (the
  `held` line)

  On a `held` line the coordinator goes on at step 4 'unless an agent or a
  watch is still at work on it'. When the unstacking agent finds that the
  commits cannot be separated, it returns `needs-user` and 'changes no state',
  and step 6 says 'the user decides again'. The item then stays on hold with no
  agent, no watch and nothing on its record to show that a question is open. In
  Phase 6, a file's pull request that is ready but needs the user to merge it
  is in the same position.

  **Impact**: While the user is away, each tick tells the coordinator to
  dispatch the same unstacking again. After a compaction it has no record that
  the question was asked, so it repeats the attempt instead of asking.

  **Suggestion**: Have the coordinator set `needs_user` and `questions` on the
  held item when it puts such a decision to the user, and unset them after the
  answer. Extend the exception to 'unless an agent or a watch is still at work
  on it, or it waits for the user'.

- 🔵 **Architecture**: A hold stops only the tick, and its exception looks at one item only (minor)
  **Location**: Phase 1, Section 1 (On hold); Phase 4, Section 5 (steps 4 to 7)
  and Section 6 (the `held` line)

  Two routes can still put a second agent on a held item. First, the hold binds
  only the tick: the result table still tells the coordinator to resume a
  subagent when the user answers its questions, and to dispatch a repair or a
  diagnosis after a failure. Second, the exception for a `held` line is about
  that item alone. The deferred item X keeps its hold until step 7, so its own
  line sends the coordinator from step 4 to step 6 while an agent is still
  unstacking its dependent Y. Step 7 says such a repeat 'does no harm', which
  is true only when no agent is at work.

  **Impact**: If the user answers Y's earlier question while Y is being
  unstacked, the resumed step and the unstacking agent work in the same
  workspace. The second route is less likely, since Y's own line says to wait,
  but the text for X does not.

  **Suggestion**: Define 'on hold' as: no agent is started on the item except
  by 'Deferring an item', and an answer to its question is written to the
  answers file but acted on only after the hold ends. Word the exception as
  'unless an agent or a watch is still at work on any item of this deferral'.

- 🔵 **Correctness**: Recovery can record a split-off item before its parent's `W2` has produced it (minor)
  **Location**: Phase 4, Section 7: Open obligations; Section 2: Adding an item

  "Adding an item" says that a split-off item is journalled when the user
  agrees and recorded only when the parent's `W2` returns `done`. The recovery
  rule has no such exception: "Record an agreed item that has no record." If
  the session restarts or compacts while `W2` is still splitting, the journal
  holds the agreement and no record exists. The same window affects a follow-up
  that the user defers when agreeing to the split: "Deferring an item" step 3
  would set `on_hold` on a key with no record, which creates a record without
  `status`, and the next tick fails on it.

  **Impact**: Read on its own, the recovery rule records the item early,
  starting at `W1`. When `W2` returns, the same item is recorded again from its
  folder, and two issues can be created.

  **Suggestion**: Add to the recovery rule: "except a split-off item whose
  parent is still at `W2`: it is recorded when that step returns". Say that a
  follow-up deferred at the split is first recorded, with `on_hold` already in
  its JSON, and then deferred from step 4.

- 🔵 **Correctness**: "The lowest" is ambiguous when a chain is unstacked over several ticks (minor)
  **Location**: Phase 4, Section 5: Deferring an item, step 6

  Step 6 unstacks "the held ones" from the lowest up and says "The lowest is
  then stacked on nothing, so unset its `stacked_on`". Take A deferred, B
  stacked on A, and C on B. Once B is unstacked, its `on_hold` is gone, and the
  next tick's `held` line sends the coordinator back to step 4. The lowest item
  still held is now C, which should stay stacked on B.

  **Impact**: A coordinator that resumes after a compaction could unset C's
  `stacked_on` while its pull request still targets B's branch. No landing
  update would then follow B's merge, and C could merge into B's old branch.

  **Suggestion**: Define it by the record: "The item whose `stacked_on` names
  the deferred item is then stacked on nothing: unset its `stacked_on`. Every
  other keeps it."

- 🔵 **Correctness**: When the item turns out to have merged, dependents deferred with it are released without asking (minor)
  **Location**: Phase 4, Section 5: Deferring an item, step 4

  In step 1 the user may defer the dependents too. If the first item is then
  found merged, step 4 says to "unset every `on_hold` of this deferral, and
  stop here". That also frees a dependent that the user chose to defer, before
  its status was set to `deferred`.

  **Impact**: The dependent goes on in the run, and could be merged, against
  the user's recorded words. This needs a merge to land in the short time
  before the watch is stopped.

  **Suggestion**: Limit the sentence to the items held for `unstacking`. For a
  dependent that was to be deferred as well, tell the user that its base has
  merged and ask whether the deferral stands; keep its hold until they answer.

- 🔵 **Documentation**: Not said what to do with the result of a held item's last step (minor)
  **Location**: Phase 4, Section 5: Deferring an item (step 4)

  Step 4 says 'Let a running step of a held item return', but not how to treat
  its result. The result table still applies: `needs-user` puts the questions
  to the user, a checkpoint asks for a go-ahead, and `failed` dispatches a
  diagnosis.

  **Impact**: The user defers an item while its `W6` runs. `W6` returns
  `needs-user`, and the coordinator asks the user three design questions about
  an item they have just deferred.

  **Suggestion**: Add to step 4: 'For the item to defer, do not act on that
  result: name any open question in a journal entry instead.' An item to
  unstack keeps the normal handling.

- 🔵 **Documentation**: `OW` still says every `done` is a checkpoint at level 5 (minor)
  **Location**: Phase 3, Section 3: A safeguard for checkpoints

  The plan says no checkpoint follows `W14`, 'not even at level 5', and that
  `involvement-levels.md` and the authority block say so. It does not list
  `OW:229`, which reads 'At level 5 every `done` is a checkpoint'.

  **Impact**: The coordinator reads `OW` on every tick and would ask for a
  go-ahead on a finished item. The rule 'An item with no next step becomes
  `done`' limits the harm to a needless question and a short reopening of the
  item.

  **Suggestion**: Add `OW:229` to the changes: 'At level 5 every `done` but
  `W14`'s is a checkpoint.'

- 🔵 **Safety**: A held item that waits for the user is worked on again at every tick (minor)
  **Location**: Phase 4, Section 6: The coordinator (the `held` line); Phase 6,
  Changes Required

  The text that fails: "`held <key> <reason>` — go on with "Deferring an item"
  at step 4, unless an agent or a watch is still at work on it." Two states
  have neither an agent nor a watch and still must not go on. In the first,
  "Unstacking an item" returned `needs-user` because the commits cannot be
  separated. In the second, the deferral's pull request is ready but the run
  has no merge authority, so its watch has ended and the user must merge.

  **Impact**: The user is away overnight while other items keep the run
  ticking. Each tick dispatches the unstacking again in the same workspace, or
  dispatches "Landing a deferred item's file" again for a pull request that is
  already open. Nothing is merged or lost, but the run spends subagents without
  limit and may push or raise the same thing more than once.

  **Suggestion**: Extend the condition to "unless an agent, a watch or the user
  is still at work on it", and record that state so that it survives a
  compaction. For an unstacking that cannot be done, set `needs_user` on the
  item. For a pull request that waits for the user, add a wait. When a
  `deferral_pr` exists, always check or watch it instead of dispatching the
  brief for a new one.

- 🔵 **Documentation**: The safeguard no longer names who acts (suggestion)
  **Location**: Phase 3, Section 3: A safeguard for checkpoints

  The bullet now reads 'for a subagent that forgot … it sets `paused` before
  any tick. Without a question on file, it prepares one'. The coordinator is no
  longer mentioned, so 'it' appears to mean the subagent.

  **Impact**: An implementer could put the safeguard in `AWI`, where it cannot
  catch the subagent that forgot.

  **Suggestion**: Write 'the coordinator sets `paused` before any tick' and
  name the place, the `done` row of `OW`'s result table.

### Assessment

Every third-pass finding is resolved. Four of the five lenses found no major
problem. One remains, which two other lenses rated minor: the `held` line sends
the coordinator back to work that waits for the user or the tracker. The plan
is acceptable, so the verdict is COMMENT.

That finding and the minor ones were fixed after this pass, each with a
sentence or two. Those last edits were read against the text but not reviewed
again.
