---
type: "pr-review"
id: "380-review-2"
title: "[PP-1109] Build the first round of user feedback into the orchestration skills (phases 1 to 6)"
date: "2026-12-30T08:39:14+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:380"
relates_to: ["pr-review:380-review-1"]
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "safety", "test-coverage", "documentation", "architecture", "code-quality"]
review_number: 2
pr_number: 380
tags: ["skills", "orchestration"]
last_updated: "2026-12-30T08:39:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #380 - [PP-1109] Build the first round of user feedback into the orchestration skills (phases 1 to 6)

**Verdict:** COMMENT

This second review covers the changes from `67d31c1b` to `f712f9f2`. All 12 major findings of the first review are resolved in the skill text and the scripts, not only in the replies. `recover` and `continue` hold up well, and no interruption was found that merges a pull request without a recorded approval where one was already due. Six new major findings remain (19 minor, none critical). Most sit where a user's decision or a wait ends in a way the text does not name.

### The 12 Major Findings of the First Review

| Finding | State | Evidence |
|---|---|---|
| An interrupted repair can merge without approval | resolved | `next` names the stage, `approved` is unset before the change, and a lost watch goes back through the approval check. A smaller gap remains for an `update` that the tick starts. |
| A resumed step is stranded by a restart | resolved | The item is set `running` first, and `recover` prints `ask` or `resume` for each status. |
| A take-back is only in the journal | resolved | `on_hold: take-back` keeps it on the record; repeating the steps ends in the same state. |
| A take-back skips the go-ahead | resolved | The question stays on the record, and a go-ahead that is due sets the item `paused`. |
| A question on a stacked item stops the deferral | resolved | Such a question no longer counts. A go-ahead left by `W2` at level 5 can still be read as one that does (minor). |
| A parent deferred during `W2` loses its split-off items | resolved | `W2` finishes once its split is agreed, and `recover` prints `split-off`. |
| No one records that a landing stage waits for the user | resolved as reported | The same gap stands for the outcomes `blocked` and `failed` (new major). |
| A stopped watch keeps its slot | resolved | The item is set `ready`, by the steps and by `recover`. |
| The report says `moving` with only held items | resolved | Run on a copy: `halted (1 on hold: a)`. |
| No rule to record the coordinator's own question | resolved | The rule stands in `SKILL.md` and in the glossary. It has no end for the merge question (new major). |
| The coordinator's question shares `needs_user` | resolved | It has its own field, which `recover` and the report both read. |
| An older run's item is briefed as "not created yet" | resolved | One instruction at the resume, by decision D58. Its test does not check the instruction itself (minor). |

### Cross-Cutting Themes

- **A question and its wait end apart** (flagged by: correctness, architecture, documentation) — the request to merge is held in `open_decision` and in a wait. Each can outlive the other, and `continue` and `recover` then act on the one that is out of date.
- **A decision that arrives while a watch runs** (flagged by: safety) — a request to defer, or to approve every pull request, does not stop a watch that may merge in the next minute.
- **A landing stage has fewer status rules than a pipeline step** (flagged by: architecture, documentation, correctness) — `blocked`, `failed`, and an `update` that the tick starts are not recorded.

### Tradeoff Analysis

- **Safety vs effort for the user**: a hold set before the dependents are discussed can turn out not to be needed. It costs one write to undo; an unwanted merge costs a revert.

### Strengths

- ✅ Recovery is a pure function over the state, so every status can be tested without files.
- ✅ After an interruption, every way back to an item's watch goes through one tested decision in the tick. A missing level counts as the highest one.
- ✅ `continue`, and `next` with `status`, are single writes. Most half-written states of the first review can no longer occur.
- ✅ The take-back uses the existing hold, so it gets the `held` line and the open run at no extra cost.
- ✅ The documents' lists of hold reasons, recovery lines and steps a deferral needs are tested against the scripts.

### Additional Findings

Below the limit of ten inline comments:

- 🔵 `.claude/skills/orchestrate-work/reference/scheduling.md:268` — **When the base merged after all, a higher stacked item loses its hold too early** (Safety). D is stacked on A and B on D; A and D are to be deferred. A has merged, so B's `unstacking` hold is unset while D stays held. Step 7 unstacks only held items, so B keeps D's commits. Unset the hold only of items not stacked on one still held.
- 🔵 `.claude/skills/advance-work-item/SKILL.md:210` — **The item can be dispatched while its subagent still changes documents** (Safety). `next` and `status` are written before the documents are validated and fixed. A tick in between starts a second agent in the same workspace. Validate first; make that write the last act.
- 🔵 `.claude/skills/advance-work-item/reference/steps.md:53` — **`W1.1` with `after_sync` writes `next` apart from `status`** (Correctness). An interruption at level 5 leaves `{running, W12}`, and `recover` resumes `W12` without its go-ahead. Decide the status first, write both in one write, then unset `after_sync`.
- 🔵 `.claude/skills/orchestrate-work/SKILL.md:245` — **The approval the coordinator asks for has two possible fields** (Documentation). Section 2 points to `open_decision`, the glossary to `needs_user`. In the first, `continue` does not end it. Name `needs_user` and `questions` here.
- 🔵 `.claude/skills/orchestrate-work/SKILL.md:273` — **A watch that fails twice leaves an item with no question and no next move** (Architecture). `{failed, L7}` moves on only after a restart. Ask the user by an open decision.
- 🔵 `.claude/skills/orchestrate-work/reference/scheduling.md:182` — **"Long external waits" still gives the old command for a released wait** (Documentation). `set … status ready` ignores a second wait. Point to "Releasing a wait" only.
- 🔵 `.claude/skills/orchestrate-work/reference/scheduling.md:260` — **A stacked item whose live session was stopped halfway stays `paused` with no reason** (Documentation). Set it `ready`: the hold keeps it from being dispatched.
- 🔵 `.claude/skills/orchestrate-work/reference/recovery-and-hand-over.md:54` — **A journal entry can never "name the same round"** (Documentation). Only the answers file has a round. Limit that test to it, and for the journal ask for an entry on the same decision that is newer than the question.
- 🔵 `.claude/skills/orchestrate-work/reference/glossary.md:233` — **The glossary withdraws an approval where `/land-pr` keeps it** (Documentation). "Before anything else in the pull request changes" includes a clean rebase and a new description. Use the scope of `/land-pr`.
- 🔵 `.claude/skills/orchestrate-work/reference/journal-pr.md:82` — **No rule for a journal pull request that is behind its base or has changes requested** (Documentation). Watch statuses 3 and 6 need the same brief as 1 and 2.
- 🔵 `.claude/skills/orchestrate-work/scripts/run_state.py:322` — **`recover` decides without the lock and makes one write per correction** (Code Quality). A step that writes in between is overwritten. Decide and write under one lock, as `continue_item` does.
- 🔵 `.claude/skills/orchestrate-work/scripts/recovery.py:26` — **An unknown `--live` key is ignored** (Code Quality). Run on a copy: `--live PP-1` for a record with another key sets the live watch's item `ready`, so a second watch can start. `continue` with an unknown key ends in a bare `KeyError`. Refuse both by name.
- 🔵 `.claude/skills/report-progress/scripts/render_progress.py:120` — **A leftover `paused_for` counts as "needs you"** (Code Quality, Architecture). `recover` asks for the status `paused` as well. Give an open live session one predicate in `item_status.py`.
- 🔵 `.claude/skills/orchestrate-work/tests/test_recovery.py:267` — **Eleven broken rules pass every test** (Test Coverage). Each was broken alone on a copy, and all 388 tests of the two suites passed: a failed watch with an open decision; a landed item already at `W14`; each half of `_is_being_split`; an unstacked dependency that has a pull request; an approval that takes a place in the budget; an approved item in a run with PR review; and in the report, a live session, a run open on its own decision alone, and the question of a deferred item that is not on hold. The eleventh is the instruction to set `work_item` in an older run: its test matches only the introduction.
- 🔵 `.claude/skills/orchestrate-work/scripts/item_status.py:49` — **Three names say something else than the code** (Code Quality). `is_waited_for` means that the item itself waits; `_lacks_its_wait` is true for a draft that has one; `ANSWERED` also holds the reason of a pause.

### How This Was Checked

The three skill suites pass on a copy (441 tests). A sweep of about 1,600 record states through `recover` and the tick found no item that stops without any line, except one with a standing wait (see the inline comment on `recovery.py`) and a `ready` item with no next step, which no path that was traced produces. The states quoted in the findings were run on a copy where they say so; the rest come from reading.

## Inline Comments

### `.claude/skills/land-pr/SKILL.md:99-104` — A landing stage that returns `blocked` or `failed` leaves its item `running`
**Severity**: major | **Confidence**: high | **Lens**: architecture

This passage now records `needs-user`, and "The approval" records `ready` or `paused`. The result block also allows `blocked` and `failed`, but no part of this skill sets the status for them: "Record and return" sets only `checks`. `/advance-work-item` sets both for its own steps, and the coordinator's rows assume that it was done ("leave the item `failed`").

Failing state: `/land-pr repair` returns `failed` for the second time, so the record is `{status: running, next: repair}` with no agent. The coordinator records its question and asks. When the user answers, `run_state.py continue` refuses: "a is running: it cannot continue" (run on a copy). With `blocked`, "Releasing a wait" removes the wait but continues only a `blocked` item, so the item stays `running` with no wait and no agent.

**Impact**: The item stops, holds a parallelism slot, and the report counts it as in hand. Only a restart, through `recover`, brings it back.

**Suggestion**: In "Record and return", set `status` to `blocked` or `failed` for those outcomes and leave `next` as it is. Keep the exception for a draft refused at `L1`.

---

### `.claude/skills/orchestrate-work/SKILL.md:268` — The question "please merge" stays open after the user has merged
**Severity**: major | **Confidence**: high | **Lens**: correctness, architecture, documentation

Without merge authority, this row asks the user to merge. Section 2 says to record such a question in `open_decision` first. The user normally answers by merging on the host, not in words. The wait is then released with `run_state.py continue`, which clears only `needs_user` and `paused_for`. Neither "Releasing a wait" nor the `merged` row unsets `open_decision`.

Failing states, run on a copy:

- `{status: done, next: null, open_decision: "Merge #12?"}`: the report says `halted (1 needs you: a)`, and `recover` prints `ask a`. The run never reads as finished.
- `{status: running, next: L7, approved: true, open_decision: "Merge #12?"}`, when the session dies while the watch runs again: `recover` sets the item `blocked` and prints `ask a`, although the pull request has merged. Its dependants wait with it.

**Impact**: In a run without merge authority this can happen to every item.

**Suggestion**: In "Releasing a wait", say that a released wait for the user's merge also ends the `open_decision` that asked for it: journal it and unset the field before `continue`. Add the wait before the question, so that an interruption between the two leaves a wait that `check` can find.

---

### `.claude/skills/orchestrate-work/scripts/recovery.py:60-61` — A leftover wait makes `recover` drop an interrupted repair
**Severity**: major | **Confidence**: medium | **Lens**: correctness

A running item past `W1.1` with any wait is set `blocked`, and no `resume` line is printed. The rule is meant for a draft sync that ended just before its status was written, but it also catches a step that is really under way beside an old wait.

The `ready to merge` row adds a wait for the user's merge. If the user answers "change this first", `next` goes to `repair` and the item runs again. Nothing removes that wait.

Failing states, run on a copy with the wait `PR 12 merged` still in the register:

- `{status: running, next: repair, pr: 12}`: `recover` prints nothing and sets the item `blocked`. The half-made repair gets no agent, and the report asks the user to merge that pull request.
- Without any interruption at level 3: the repair ends `paused` and the user approves. `continue` then sets `blocked` in place of `ready`, so the watch does not start and the user is not asked to merge again.

**Impact**: The item stands still behind a condition that the user has already answered in another way.

**Suggestion**: Say in `SKILL.md` that any answer to the merge question also removes its wait, before `next` is written. In `recover`, print `resume` for a running landing stage whatever waits stand, and test `repair` and `update` with a standing wait. The present test covers only `W5` and `L7`.

---

### `.claude/skills/orchestrate-work/reference/scheduling.md:240-254` — An item can still merge while the user is asked how to defer it
**Severity**: major | **Confidence**: high | **Lens**: safety

Step 1 asks about the dependents before step 3 sets the hold and before step 4 stops the watch. Nothing stops the item's own merge while that question is open.

Failing state: A is `running` at `L7`, its watch runs with `--merge`, and B depends on A. The user says "defer A". The coordinator records A's `open_decision` and asks about B. The checks pass before the answer, and the watch merges A. An item that is not watched yet is no safer: for `{status: ready, next: L7, approved: true, open_decision: "Defer A?"}` the tick prints `watch a` (run on a copy).

**Impact**: The run merges a change that the user has just asked to leave out. Step 4 then records it as landed, and only a revert undoes it.

**Suggestion**: When the user asks to defer an item, journal it, set its `on_hold` to `deferral` and stop its watch first, and only then ask about the dependents. The open decision already keeps the `held` line from going on. If the user drops the deferral, unset the hold.

---

### `.claude/skills/orchestrate-work/reference/involvement-levels.md:46-48` — A new demand for approval does not reach a watch that already runs
**Severity**: major | **Confidence**: high | **Lens**: safety

The approval is checked only when the tick prints a line for a `ready` item at `L7`. This passage says to change the level in both places when the user changes it, but not what to do about a watch that already runs with `--merge`. No other document says it.

Failing state: a run at level 2 without PR review, and an item `running` at `L7` with no `approved`, waiting for its checks. The user says "from now on I want to approve each pull request". The coordinator raises the level or sets `pr_review`. The tick prints nothing for a `running` item, and the watch merges when the checks pass.

**Impact**: A pull request merges without the approval that the user has just asked to give.

**Suggestion**: Add here: when such a change makes an approval necessary, stop the watch of each item that has no `approved`, and set the item `ready`. The next tick then prints `approval <key>`. Do the same when the user withdraws an approval, after unsetting `approved`.

---

### `.claude/skills/orchestrate-work/reference/scheduling.md:359-367` — An item taken back while its base stays deferred stops without a sign
**Severity**: major | **Confidence**: high | **Lens**: safety

The take-back covers the item's own dependents, and a base that has merged since. It does not cover a base that is still deferred: unstacking and re-planning apply only to "each dependent that stays", and this item was deferred with its base.

Failing state: B is stacked on A, both are deferred, and the user takes back B alone. The record becomes `{status: ready, next: W5, depends_on: [a], stacked_on: a}` with A `deferred`. Run on a copy, neither `recover` nor the tick prints a line for B, and the report says `moving`. If only `depends_on` is then corrected, the tick prints `watch b`, although B's branch still holds A's commits and its pull request targets A's branch.

**Impact**: Work the user asked to have back never starts, while the report says that it moves. The half correction can merge it into the deferred branch and record it as landed.

**Suggestion**: Before step 4, check whether the item depends on, or is stacked on, an item that stays deferred. If so, ask the user to take that one back too or to re-plan this one, and unstack it before its hold ends. As a guard, never release an item whose `stacked_on` names a deferred item.

---

### `.claude/skills/orchestrate-work/SKILL.md:211-214` — Nothing says to write `next` when the tick itself prints `dispatch <key> update`
**Severity**: minor | **Confidence**: high | **Lens**: documentation, architecture, correctness

For a stacked item whose base has merged, the tick prints `dispatch <key> update` while `next` is still `L7`. This section says that `update` goes to `/land-pr` "once `next` names it", and then sets only the status. "Write `next` before you dispatch" stands only under the watch's exit status, which this path does not pass. The `failed` row also sends a failed `update` to `repair` without naming it in `next`.

After an interruption, `{status: running, next: L7}` is taken for a watch. If the stage had already unset `stacked_on`, the next tick prints `watch a`, and the rest of the stage, `/describe-pr` included, is skipped. The approval stays safe, because it is unset before a change; that is why this is minor.

**Suggestion**: Say here that for `update` and `repair`, `next` and the status `running` are set in one `set` before the dispatch, whoever asked for the stage.

---

### `.claude/skills/orchestrate-work/scripts/run_state.py:221-223` — `continue` and `recover` disagree on whether a wait holds an item at `W1`
**Severity**: minor | **Confidence**: high | **Lens**: code quality, architecture

`recovery.STEPS_NO_WAIT_STOPS` holds `W1` and `W1.1`. This function exempts only `W1.1`.

Failing state: `{status: blocked, next: W1}` with a wait. `recover` prints `recheck a`, whose rule is to let the item continue. `continue` sets it `blocked` again, and the next `recover` prints `recheck a` once more (run on a copy). The item is not created until its outside wait ends.

**Suggestion**: Keep one set of these steps in `item_status.py`, use it in both places, and correct the docstring and "Letting an item continue", which name only `W1.1`.

---

### `.claude/skills/orchestrate-work/reference/scheduling.md:290-293` — A go-ahead left by `W2` can be read as holding the deferral up
**Severity**: minor | **Confidence**: medium | **Lens**: correctness

The deferral waits for "the `needs_user` of a step the deferral needs". That goes by the step that asked, while the scripts go by the item's `next`.

At level 5, a `W2` that ends after an agreed split leaves `{status: paused, next: W3, needs_user: "Go on?"}`. The user answers "defer it". Read literally, that `needs_user` still belongs to a step the deferral needs, and step 6 says to leave the field, so the deferral waits for good. `is_overtaken_by_its_deferral` says the opposite at `W3`: `recover` prints no `ask`, and the report hides the question.

**Suggestion**: Use the scripts' test: count `needs_user` only while `next` is still that step and the status is `needs-user`. Say that a go-ahead never holds a deferral up.

---

### `.claude/skills/orchestrate-work/reference/scheduling.md:317-323` — No rule here for a `deferral_pr` that was closed without a merge
**Severity**: minor | **Confidence**: high | **Lens**: correctness

This step covers a `deferral_pr` that has merged and one that is open, and forbids a second one. A closed one fits neither.

If the session dies before the watch's exit status 4 is acted on, the `held` line leads here and no branch applies. If a wait for its merge stands and the user closes it, the wait never ends, and the `held` rule says not to go on while it stands.

**Suggestion**: Add the third case: when it is closed, remove any wait for its merge and ask the user, as an open decision. If they want a new one, unset `deferral_pr` and go back to step 2.

---

## Findings Changed or Not Posted

- **No document writes `next` for an `update` the tick starts**: documentation rated it major, architecture and correctness minor. It is minor: the approval is unset before any change, so only the rest of the stage is lost.
- **A go-ahead left by `W1` or `W2` holds a deferral up for good**: lowered from major to minor. It needs level 5 and the literal reading of one phrase; the scripts read it the right way.
- **`continue` and `recover` disagree at `W1`**: code quality rated it major. It is minor: an item at `W1` seldom has a wait, and the item moves again when that wait ends.
- **`continue_item` repeats the event logic, the budget test reads a line's prefix, `_correction` depends on the order of its rules, "one value at a time" is out of date**: style points, not posted.

## Per-Lens Results

### Correctness

**Summary**: The scripts are sound: no double dispatch, and no merge without a due approval. The gaps are where the prose meets them.

**Comments**:
- 🟡 `.claude/skills/orchestrate-work/SKILL.md:268` — The question "please merge" stays open after the user has merged
- 🟡 `.claude/skills/orchestrate-work/scripts/recovery.py:60` — A leftover wait makes `recover` drop an interrupted repair
- 🔵 `.claude/skills/orchestrate-work/SKILL.md:211` — Nothing says to write `next` when the tick itself prints `dispatch <key> update`
- 🔵 `.claude/skills/orchestrate-work/reference/scheduling.md:290` — A go-ahead left by `W2` can be read as holding the deferral up
- 🔵 `.claude/skills/orchestrate-work/reference/scheduling.md:317` — No rule here for a `deferral_pr` that was closed without a merge
- 🔵 `.claude/skills/advance-work-item/reference/steps.md:53` — `W1.1` with `after_sync` writes `next` apart from `status`

**General Findings**: none.

### Safety

**Summary**: The approval gap of the first review is closed. What remains are user decisions that arrive while a watch runs or a base stays deferred.

**Comments**:
- 🟡 `.claude/skills/orchestrate-work/reference/scheduling.md:240` — An item can still merge while the user is asked how to defer it
- 🟡 `.claude/skills/orchestrate-work/reference/involvement-levels.md:46` — A new demand for approval does not reach a watch that already runs
- 🟡 `.claude/skills/orchestrate-work/reference/scheduling.md:359` — An item taken back while its base stays deferred stops without a sign
- 🔵 `.claude/skills/orchestrate-work/reference/scheduling.md:268` — When the base merged after all, a higher stacked item loses its hold too early
- 🔵 `.claude/skills/advance-work-item/SKILL.md:210` — The item can be dispatched while its subagent still changes documents

**General Findings**: none.

### Test Coverage

**Summary**: The six test gaps of the first review are closed. Eleven other mutations pass every test.

**Comments**:
- 🔵 `.claude/skills/orchestrate-work/tests/test_recovery.py:267` — Eleven broken rules pass every test

**General Findings**: none.

### Documentation

**Summary**: The vocabulary holds together. The gaps are writes that no document assigns, and a few old phrases.

**Comments**:
- 🟡 `.claude/skills/orchestrate-work/SKILL.md:268` — The question "please merge" stays open after the user has merged
- 🔵 `.claude/skills/orchestrate-work/SKILL.md:211` — Nothing says to write `next` when the tick itself prints `dispatch <key> update`
- 🔵 `.claude/skills/orchestrate-work/SKILL.md:245` — The approval the coordinator asks for has two possible fields
- 🔵 `.claude/skills/orchestrate-work/reference/scheduling.md:182` — "Long external waits" still gives the old command for a released wait
- 🔵 `.claude/skills/orchestrate-work/reference/scheduling.md:260` — A stacked item whose live session was stopped halfway stays `paused` with no reason
- 🔵 `.claude/skills/orchestrate-work/reference/recovery-and-hand-over.md:54` — A journal entry can never "name the same round"
- 🔵 `.claude/skills/orchestrate-work/reference/glossary.md:233` — The glossary withdraws an approval where `/land-pr` keeps it
- 🔵 `.claude/skills/orchestrate-work/reference/journal-pr.md:82` — No rule for a journal pull request that is behind its base or has changes requested

**General Findings**: none.

### Architecture

**Summary**: The split between the scripts is sensible. One participant sometimes assumes a write that the other does not make.

**Comments**:
- 🟡 `.claude/skills/land-pr/SKILL.md:99` — A landing stage that returns `blocked` or `failed` leaves its item `running`
- 🟡 `.claude/skills/orchestrate-work/SKILL.md:268` — The question "please merge" stays open after the user has merged
- 🔵 `.claude/skills/orchestrate-work/SKILL.md:211` — Nothing says to write `next` when the tick itself prints `dispatch <key> update`
- 🔵 `.claude/skills/orchestrate-work/scripts/run_state.py:221` — `continue` and `recover` disagree on whether a wait holds an item at `W1`
- 🔵 `.claude/skills/orchestrate-work/SKILL.md:273` — A watch that fails twice leaves an item with no question and no next move
- 🔵 `.claude/skills/report-progress/scripts/render_progress.py:120` — A leftover `paused_for` counts as "needs you"

**General Findings**: none.

### Code Quality

**Summary**: The Python is small and readable. A few rules are still stated twice, and unknown keys are not refused.

**Comments**:
- 🔵 `.claude/skills/orchestrate-work/scripts/run_state.py:221` — `continue` and `recover` disagree on whether a wait holds an item at `W1`
- 🔵 `.claude/skills/orchestrate-work/scripts/run_state.py:322` — `recover` decides without the lock and makes one write per correction
- 🔵 `.claude/skills/orchestrate-work/scripts/recovery.py:26` — An unknown `--live` key is ignored
- 🔵 `.claude/skills/report-progress/scripts/render_progress.py:120` — A leftover `paused_for` counts as "needs you"
- 🔵 `.claude/skills/orchestrate-work/scripts/item_status.py:49` — Three names say something else than the code

**General Findings**: none.
