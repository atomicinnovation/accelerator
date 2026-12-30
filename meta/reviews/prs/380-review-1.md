---
type: "pr-review"
id: "380-review-1"
title: "[PP-1109] Build the first round of user feedback into the orchestration skills (phases 1 to 6)"
date: "2026-12-30T07:31:25+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:380"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "documentation", "safety", "compatibility", "code-quality", "architecture"]
review_number: 1
pr_number: 380
tags: ["skills", "orchestration"]
last_updated: "2026-12-30T07:31:25+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #380 - [PP-1109] Build the first round of user feedback into the orchestration skills (phases 1 to 6)

**Verdict:** COMMENT

The structure is sound: one definition of a closed item, a hold kept beside the status, a stable record key, and write orders chosen so that most interruptions repeat a harmless step. The seven lenses found nothing critical, and no wrong dispatch in `run_state.py`. The weak points are in the documents, at the moments a real run would meet: a question that is being answered, a deferral that is under way, and a landing stage that is interrupted. Most need a sentence or two; three may need one more field on the record.

### Cross-Cutting Themes

- **Who records that a question is open, and who answers for the item meanwhile** (flagged by: correctness, safety, architecture, documentation): a step resumed with answers is never set `running`, a landing stage records no question, and the coordinator's own question has no rule where it asks and shares its field with the step.
- **A change of mind around a deferral** (flagged by: correctness, safety, architecture): a take-back can be lost or skip a go-ahead, a question on a stacked item can stop the deferral, and an agreed split can be dropped.
- **A held item is invisible outside the dispatch** (flagged by: code quality, correctness, test coverage, architecture): the report calls the run moving, and a stopped watch keeps its parallelism slot.

### Tradeoff Analysis

- **Safety vs simplicity of the record**: a field for a landing stage in progress, for a pending take-back and for the coordinator's question would each close a gap that prose alone closes less surely. Each also adds one more field to keep. A status set at the right moment is enough for the resumed step and for the stopped watch.

### Strengths

- ✅ `item_status.py` is the only definition of settled, deferred and closed. A test holds the report and the dispatch to it over all nine statuses.
- ✅ The hold is a field beside the status, so a step that returns late cannot set a deferred item going again.
- ✅ The write orders are chosen for interruptions and say why: the journal before the record, the wait before the follow-up, `next` before `landed`, and stacked items held first.
- ✅ `deferral_pr` is kept apart from `pr`, so the run cannot merge the item the user deferred by landing its file.
- ✅ The scripts read every new field as optional and find an item by either name, so an old state file loads and ticks.
- ✅ The decision protocol has the same content in the glossary, the briefs and the questions template.

### Additional Findings

Below the limit of ten inline comments:

- 🟡 `orchestrate-work/reference/scheduling.md:226` — **The coordinator's own question shares `needs_user` with the running step** (Architecture). The user says to defer an item while its `W9.2` runs, and step 1 asks about its dependents. The hold and the journal entry come only after the answer. `W9.2` returns with a question of its own and overwrites `needs_user` and `questions`; after a compaction, no trace of the request to defer is left. The reverse happens too: unsetting `needs_user` on the coordinator's answer hides the step's open question. `proposals` has a field of its own for this very reason (D29). Give the coordinator's question one as well.
- 🟡 `orchestrate-work/reference/briefs.md:69` — **An item of an older run is briefed as "not created yet"** (Compatibility). A record written before this change has no `work_item`; the glossary then takes the record key as the ID, but this line, and the live, landing, diagnosis and decision briefs, say "not created yet". Say it only for a run-local key. "Landing the item's file" step 1 ("no work-item ID yet") has the same ambiguity, and could send an existing item to `W1`.
- 🔵 `orchestrate-work/tests/test_documents.py:156` — **The protocol test passes when the four parts of the target summary are deleted** (Test Coverage). Checked on a copy: with the four defining bullets removed from the glossary, all 222 tests of the two suites pass, because the worked example repeats the words. With items 1 to 4 removed, only the trade-off test fails. Search the protocol's own passage, and match each part as a label.
- 🔵 `orchestrate-work/tests/test_run_state.py:458` — **No test gives a stacked item a second, unsettled dependency** (Test Coverage). Checked on a copy: `dependency is base` changed to `base is not None`, or the `continue` changed to `return True`, passes every test.
- 🔵 `orchestrate-work/tests/test_run_state.py:480` — **The hold is not tested on a landed item** (Test Coverage). Checked on a copy: with the closed-for-this-run check moved before the hold, every test passes. Deferral step 4 creates this state when the pull request has merged after all.
- 🔵 `orchestrate-work/tests/test_documents.py:92` — **The refusal of a draft ID at `L1`, and the target of `W1.1`'s sync, have no test** (Test Coverage). Checked on a copy: with the refusal removed from `land-pr`, every test passes.
- 🔵 `orchestrate-work/tests/test_documents.py:191` — **Only one of the deferral's order-critical writes is pinned** (Test Coverage). Pin the order of all four: the hold, the landing of the file, `deferred`, and the end of the hold.
- 🔵 `orchestrate-work/reference/scheduling.md:278` — **The deferral's `W1.1` is refused for a draft already past it** (Correctness, Architecture). In an older run a draft can be at `W6`. `/advance-work-item` then finds that `next` is not `W1.1`, and returns `failed`. Set `next` to `W1.1` first and name the former `next` as the step that follows, as for `L1`'s refusal.
- 🔵 `orchestrate-work/reference/scheduling.md:115` — **The step that follows a repeated `W1.1` is lost if its dispatch is delayed** (Correctness). After `L1` refuses a draft, only the coordinator's memory says that the brief must name `W12`. If the budget is full or the session is compacted before that dispatch, `W1.1` goes on by the step plan, which can send a finished item back to its first steps. Keep the step on the record.
- 🔵 `orchestrate-work/reference/scheduling.md:245` — **A live session that is still open can revive a deferred item** (Safety). Its item is `paused`, not `running`, so step 4 does not wait for it. When it ends after the hold, it sets a new status over `deferred`. Treat `paused_for: live session` as a running step.
- 🔵 `orchestrate-work/reference/scheduling.md:244` — **Stopping the watch does not withdraw a merge already requested** (Safety). `watch_pr.py` prints `merge requested` and goes on polling. On a base with a merge queue the pull request can still land later. After that line, wait until the host shows the pull request merged or out of the queue.
- 🔵 `orchestrate-work/reference/briefs.md:214` — **Unstacking retargets the pull request before the clean branch is pushed** (Safety). Until step 5 the host shows the deferred commits in a pull request against the default branch. Push first, then retarget, as `advance-work-item` does.
- 🔵 `orchestrate-work/reference/briefs.md:88` — **The live-session brief lacks the item file, the default branch and who makes the workspace** (Documentation). At level 4 an item's first step can be `W3` in a live session. `/advance-work-item` then needs these inputs, and the session is to start in a workspace that does not exist yet.
- 🔵 `orchestrate-work/reference/briefs.md:263` — **Briefs that load no skill of the run name `run_state.py` without its path** (Documentation). "Preparing a decision", "Landing a deferred item's file" and the protocol block all do. The questions template also asks for a time from `now.py`. Give absolute paths, as for the template.
- 🔵 `advance-work-item/reference/steps.md:46` — **`W1.1` has no rule for the `resumed` row of a finished promotion** (Compatibility). `/sync-work-items` reports `resumed`, not `promoted`, when it completes a retirement that an earlier run left unfinished. Accept it in step 3, with the key from `<old>-><new>`.
- 🔵 `advance-work-item/reference/steps.md:70` — **`/refine-work-item` does not write the agreed kind and dependencies** (Compatibility). It derives the kind from the parent, and under `{tracker}` its create call has no `blocked_by`. A deferred follow-up then lands without naming what it waits for. Set both with the `/update-work-item` call that sets the status `blocked`.
- 🔵 `orchestrate-work/reference/scheduling.md:55` — **Two rules disagree on when a split-off item is recorded** (Architecture). The JSON value is to be written "in a tick", to avoid a permission prompt, but `split_off` is to be settled "before the next tick". State one order: invoke the tick, record the items, then run `run_state.py tick`.

## Inline Comments

### `.claude/skills/orchestrate-work/reference/recovery-and-hand-over.md:49` — An interrupted repair or update can be merged without the user's approval
**Severity**: major | **Confidence**: high | **Lens**: safety

This rule cannot tell an item whose watch ran from one whose `/land-pr repair` or `update` ran. Both have `next` at `L7`, and section 4 of `SKILL.md` marks an item `running` before each dispatch. Both stages push first and unset `approved` only at their end (`land-pr`, "The approval").

Scenario at level 3: the user approves the pull request, a check fails, and a repair changes the code and pushes it. The session restarts before the repair ends. The record says `running`, `L7`, `approved: true`, so the new coordinator restarts the watch with `--merge`.

**Impact**: Code the user has never seen is merged under an approval given for an earlier version. The unfinished repair gets no resume agent.

**Suggestion**: In `update` and `repair`, unset `approved` before pushing a change to the item's own code or documents. Also make a landing stage in progress visible on the record (a field set at its dispatch and unset when it ends), and let this rule dispatch a resume agent when it is set.

---

### `.claude/skills/orchestrate-work/SKILL.md:231` — A step resumed with the user's answers is stranded by a restart
**Severity**: major | **Confidence**: high | **Lens**: correctness, safety, architecture, documentation

This row resumes the subagent but does not set the item `running`, so it stays `needs-user` while its step works. A checkpoint answered with changes (`involvement-levels.md`) leaves it `paused` in the same way. The resumed subagent first clears `needs_user` (`advance-work-item`, section 5).

If the session restarts then, the record says `needs-user` with no question. The recovery rules cover only `running`, `landed` and `blocked`; "Open obligations" excludes `needs-user` and `paused`; the tick dispatches only `ready` items. Two neighbouring gaps end the same way: an item marked `failed` whose resume agent is lost too, and a go-ahead interrupted between unsetting `needs_user` and changing the status.

**Impact**: The item stops for good, reported as needing a user who has already answered. While the resumed step runs it is also outside the parallelism budget.

**Suggestion**: Set the item `running` before resuming its subagent or dispatching a resume agent, here, in "Checkpoints" and in "When a subagent stops". In the recovery rules, add one for a `needs-user`, `paused` or `failed` item with no live agent: resume it when its answers file answers the last round, otherwise ask again. Except an item paused for a live session.

---

### `.claude/skills/orchestrate-work/reference/recovery-and-hand-over.md:67-74` — A take-back that is only in the journal is never applied after an interruption
**Severity**: major | **Confidence**: high | **Lens**: correctness, safety

This comparison covers an item deferred in the journal and still open in the records, but not the reverse: an item the user took back that is still `deferred` or on hold.

The gap can last hours. `scheduling.md` says to journal the take-back and, "if the deferral is still under way, finish it first", which waits for the `deferral_pr` to merge. After a compaction in that time, the `on_hold` obligation finishes the deferral and nothing then lets the item continue. Step 5 of "Landing the item's file" also adds a journal entry naming the merged pull request, so the take-back is no longer "the latest entry about an item".

**Impact**: The item counts as closed, and the run can finish without work the user asked to have back.

**Suggestion**: Add the reverse rule: for an item taken back there and still `deferred` or held for `deferral` here, finish any deferral under way, then let it continue. Say that the latest *decision* about an item counts, not the latest entry. A field on the record for a pending take-back would be sturdier than the journal alone.

---

### `.claude/skills/orchestrate-work/reference/scheduling.md:322-325` — Taking back an item deferred at a checkpoint skips the user's go-ahead
**Severity**: major | **Confidence**: high | **Lens**: correctness

A step that ends at a checkpoint has already set `next` to the following step and the status to `paused`. Deferral step 6 overwrites that status and unsets `needs_user`, so the record no longer shows that a go-ahead is owed. A take-back then uses "Letting an item continue", which sets the item `ready`.

Scenario at level 3: `W8` ends with `next` `W9.1`. Asked for the go-ahead on the plan, the user defers the item, and later takes it back. The next tick prints `dispatch <key> W9.1`.

**Impact**: Implementation starts on a plan the user never approved, although level 3 gives them "each plan before implementation". At level 5 this applies to every step. Only the pull request's approval is safe, because it has a field of its own.

**Suggestion**: Keep the fact on the record when a `paused` item is deferred. On a take-back, set such an item `paused` again and put its go-ahead to the user before it continues. The same is needed for a step's question that was still open: ask it again rather than dispatch the step without an answer.

---

### `.claude/skills/orchestrate-work/reference/scheduling.md:262-269` — A question on a stacked item that stays can stop the deferral for good
**Severity**: major | **Confidence**: high | **Lens**: correctness

On a `held` line the deferral waits while an item of it "waits for the user (its `needs_user` is set)". The exception covers only a question raised by a step of "an item to defer", not one raised by a step of an item held for `unstacking`.

Scenario: the user defers A. B is stacked on A, stays in the run, and has an open question from its `W6`. The user answers it. The glossary ("On hold") says that the answer is acted on when the hold ends, and only the resumed subagent clears `needs_user`. So `needs_user` stays set, every `held` line says not to go on, and the hold never ends. "Unstacking" step 3 shows that this state is expected.

**Impact**: Read literally, A's deferral and B's unstacking both stop after the user has answered. Before the answer, B's unrelated question already holds up the landing of A's file.

**Suggestion**: Let only a question about the deferral itself hold it up: the coordinator's own, one from the unstacking, or one from `W1`, `W1.1` or the landing of the file. A question from any other step of a held item does not count, whether the item is to be deferred or unstacked.

---

### `.claude/skills/orchestrate-work/reference/scheduling.md:245-246` — Deferring a parent during its W2 strands or loses the items split off it
**Severity**: major | **Confidence**: high | **Lens**: correctness, architecture

For an item to defer, "do not act on the result" also covers a `W2` whose split the user has already agreed. `SKILL.md` says the opposite of its `split_off`: "add those items … before you tick".

- **`W2` returns**: if the result is left alone, the agreed items are recorded only at the next resume or before the run closes. A follow-up then depends on a deferred parent, so `_released` holds it at `W5` for good. It had no record when step 1 listed the dependents, so the user was not asked about it.
- **The session restarts during `W2`**: the parent's step "counts as returned" (`recovery-and-hand-over.md`) and gets no agent, so `next` stays `W2` and `split_off` is never set. The journal comparison skips an agreed item "whose parent is still at `W2`", so it is never recorded.

**Impact**: Work the user agreed to add hangs, or is dropped without a message.

**Suggestion**: Make `W2` an exception once its split is agreed: let it finish, with a resume agent if needed, and record what is in `split_off` (and `proposals`) before the deferral goes on. In step 1, count agreed split-off items without a record among the dependents the user decides about.

---

### `.claude/skills/land-pr/SKILL.md:94-97` — No one records that a landing stage waits for the user
**Severity**: major | **Confidence**: high | **Lens**: architecture

For a question passed back, this passage says only to write the questions file and return `needs-user`. It sets neither `status`, `needs_user` nor `questions`: "The approval" sets them for a checkpoint only, "Record and return" sets only `checks`, and the coordinator's `needs-user` row does not set them either. `advance-work-item` sets all three for its own steps.

Scenario: `L5` passes back a contested finding. The record still says `running` at `W12`.

**Impact**: The report shows the item as work in hand, not as waiting for the user, and it keeps a parallelism slot. After a compaction, recovery starts a resume agent instead of putting the question to the user. The new "On a `held` line" and "Open obligations" rules read `needs_user`, so they cannot see this question.

**Suggestion**: Tell the stage to set `needs_user`, `questions` and the status `needs-user` before it returns, and to clear `needs_user` when it reads the answers. Leave out the draft refusal at `L1`, which the coordinator settles itself.

---

### `.claude/skills/orchestrate-work/reference/scheduling.md:244` — A deferred item whose watch was stopped keeps a parallelism slot
**Severity**: major | **Confidence**: high | **Lens**: architecture, correctness

This step stops the watch but leaves the status `running`, which section 5 of `SKILL.md` set before the watch. `plan_tick` counts every `running` item against the budget, held or not. The status changes only at step 6, after the `deferral_pr` has merged. Recovery does it differently: "set an item that was `running` at `L7` `ready` instead". A held item whose step "counts as returned" there keeps `running` too.

**Impact**: With a budget of 1, the script's default, no other item is dispatched until the pull request for the item's file merges, which can mean a night's wait for the user. The report still says the run is in hand.

**Suggestion**: Set the item `ready` once its watch is stopped, and in recovery when its step counts as returned. The hold already keeps the tick from dispatching it.

---

### `.claude/skills/report-progress/scripts/render_progress.py:85-90` — The report says 'moving' when only held items are left
**Severity**: major | **Confidence**: high | **Lens**: code quality, correctness, test coverage

`flow_state` counts every open `ready` or `running` item as in hand and never reads `on_hold`; `item_line` does not show it either. I ran both scripts on a state with two `ready` items, one held for `deferral` and one for `unstacking`. The tick printed only the two `held` lines. The report printed `moving`, and `W9.1 ready` for both items.

**Impact**: The coordinator relays the report as it is. During a deferral whose pull request waits for the user, the user is told that work is under way, and nothing says that an item is held or why. The glossary calls that state **halted**: "nothing can move until someone acts".

**Suggestion**: Do not count a held `ready` item as in hand (a held `running` step still works), name the held items in the reason, so that `halted (…)` is never empty, and add the hold to the item's line. Give the predicate its place in `item_status.py`, and pin it with a held item beside the test that the report and the dispatch agree.

---

### `.claude/skills/orchestrate-work/SKILL.md:119-127` — The rule to record the coordinator's own question is missing where it asks
**Severity**: major | **Confidence**: medium | **Lens**: documentation

This paragraph governs every decision the coordinator puts to the user, but does not say to record the open question. That rule stands only inside "Deferring an item" in `scheduling.md`: set the item's `needs_user` and `questions`, because "after a compaction they are the only sign that you asked".

Several places here ask without a pointer to it: a second `failed`, a wait that cannot end within the run, and a closed pull request (watch status 4). At that point nobody has deferred anything, so the coordinator has no reason to open that section.

**Impact**: After a compaction the question is lost. A `failed` item has no recovery rule, and "Open obligations" finds such a question only through `needs_user`.

**Suggestion**: State the rule here in one sentence, or in the glossary's "Decision protocol" with a pointer from here, since this file has about 150 bytes left in its budget. Let "Deferring an item" refer to it.

---

## Findings Not Posted

Each finding was checked against the files. These were dropped or corrected:

- **A record without a status stops every tick with an error that names no item** (code quality): dropped. The behaviour is older than this change, the plan excludes the validation of statuses and keys, and `scheduling.md` already asks for each record to be written whole.
- **The protocol test passes when items 1 to 4 are deleted** (test coverage): corrected. The trade-off test fails in that case. Only the loss of the four target-summary bullets goes unnoticed, so the finding is minor.
- **`W1.1` can commit a half-finished promotion** (compatibility): this part was not proven and is left out. The missing rule for the `resumed` row is kept.
- **The live-session brief lacks inputs** (documentation): lowered from major to minor. The coordinator can name the file under "Documents", and a split-off item with a draft ID gets its workspace at `W1.1`.

## Per-Lens Results

### Correctness

**Summary**: The scripts agree with each other and with the main sequences. The gaps are in the prose around them: a deferral that can stop for good, a take-back that is lost or skips a go-ahead, and a resumed step with no recovery rule.

**Comments**:
- 🟡 `orchestrate-work/SKILL.md:231` — A step resumed with the user's answers is stranded by a restart
- 🟡 `orchestrate-work/reference/recovery-and-hand-over.md:67` — A take-back that is only in the journal is never applied after an interruption
- 🟡 `orchestrate-work/reference/scheduling.md:322` — Taking back an item deferred at a checkpoint skips the user's go-ahead
- 🟡 `orchestrate-work/reference/scheduling.md:262` — A question on a stacked item that stays can stop the deferral for good
- 🟡 `orchestrate-work/reference/scheduling.md:245` — Deferring a parent during its W2 strands or loses the items split off it
- 🟡 `orchestrate-work/reference/scheduling.md:244` — A deferred item whose watch was stopped keeps a parallelism slot
- 🟡 `report-progress/scripts/render_progress.py:85` — The report says 'moving' when only held items are left
- 🔵 `orchestrate-work/reference/scheduling.md:278` — The deferral's `W1.1` is refused for a draft already past it
- 🔵 `orchestrate-work/reference/scheduling.md:115` — The step that follows a repeated `W1.1` is lost if its dispatch is delayed

**General Findings**: none.

### Test Coverage

**Summary**: Most new branches of the scripts have a test that fails when the branch is broken. A few rules survive an obvious mutation, and critical rules of the documents have little or no pin.

**Comments**:
- 🟡 `report-progress/scripts/render_progress.py:85` — The report says 'moving' when only held items are left
- 🔵 `orchestrate-work/tests/test_documents.py:156` — The protocol test passes when the four parts of the target summary are deleted
- 🔵 `orchestrate-work/tests/test_run_state.py:458` — No test gives a stacked item a second, unsettled dependency
- 🔵 `orchestrate-work/tests/test_run_state.py:480` — The hold is not tested on a landed item
- 🔵 `orchestrate-work/tests/test_documents.py:92` — The refusal of a draft ID at `L1`, and the target of `W1.1`'s sync, have no test
- 🔵 `orchestrate-work/tests/test_documents.py:191` — Only one of the deferral's order-critical writes is pinned

**General Findings**: none.

### Documentation

**Summary**: The vocabulary and the cross-references hold together. The gaps are rules and inputs that the reader who needs them cannot see.

**Comments**:
- 🟡 `orchestrate-work/SKILL.md:231` — A step resumed with the user's answers is stranded by a restart
- 🟡 `orchestrate-work/SKILL.md:119` — The rule to record the coordinator's own question is missing where it asks
- 🔵 `orchestrate-work/reference/briefs.md:88` — The live-session brief lacks the item file, the default branch and who makes the workspace
- 🔵 `orchestrate-work/reference/briefs.md:263` — Briefs that load no skill of the run name `run_state.py` without its path

**General Findings**: none.

### Safety

**Summary**: Most interruptions between two writes lead back to a repeatable step. The exceptions concern the approval, the take-back and a resumed agent.

**Comments**:
- 🟡 `orchestrate-work/reference/recovery-and-hand-over.md:49` — An interrupted repair or update can be merged without the user's approval
- 🟡 `orchestrate-work/SKILL.md:231` — A step resumed with the user's answers is stranded by a restart
- 🟡 `orchestrate-work/reference/recovery-and-hand-over.md:67` — A take-back that is only in the journal is never applied after an interruption
- 🔵 `orchestrate-work/reference/scheduling.md:245` — A live session that is still open can revive a deferred item
- 🔵 `orchestrate-work/reference/scheduling.md:244` — Stopping the watch does not withdraw a merge already requested
- 🔵 `orchestrate-work/reference/briefs.md:214` — Unstacking retargets the pull request before the clean branch is pushed

**General Findings**: none.

### Compatibility

**Summary**: The scripts are backward compatible. The briefs are not yet: they read a missing `work_item` as an item that does not exist.

**Comments**:
- 🟡 `orchestrate-work/reference/briefs.md:69` — An item of an older run is briefed as "not created yet"
- 🔵 `advance-work-item/reference/steps.md:46` — `W1.1` has no rule for the `resumed` row of a finished promotion
- 🔵 `advance-work-item/reference/steps.md:70` — `/refine-work-item` does not write the agreed kind and dependencies

**General Findings**: none.

### Code Quality

**Summary**: The scripts are small, readable and well factored. The report was not taught about the hold.

**Comments**:
- 🟡 `report-progress/scripts/render_progress.py:85` — The report says 'moving' when only held items are left

**General Findings**: none.

### Architecture

**Summary**: The structure is sound. The weak points are writes with no clear owner around a user's question.

**Comments**:
- 🟡 `orchestrate-work/SKILL.md:231` — A step resumed with the user's answers is stranded by a restart
- 🟡 `orchestrate-work/reference/scheduling.md:245` — Deferring a parent during its W2 strands or loses the items split off it
- 🟡 `land-pr/SKILL.md:94` — No one records that a landing stage waits for the user
- 🟡 `orchestrate-work/reference/scheduling.md:244` — A deferred item whose watch was stopped keeps a parallelism slot
- 🟡 `orchestrate-work/reference/scheduling.md:226` — The coordinator's own question shares `needs_user` with the running step
- 🔵 `orchestrate-work/reference/scheduling.md:278` — The deferral's `W1.1` is refused for a draft already past it
- 🔵 `orchestrate-work/reference/scheduling.md:55` — Two rules disagree on when a split-off item is recorded

**General Findings**: none.
