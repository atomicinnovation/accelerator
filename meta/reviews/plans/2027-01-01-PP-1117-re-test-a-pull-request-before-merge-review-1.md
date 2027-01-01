---
type: "plan-review"
id: "2027-01-01-PP-1117-re-test-a-pull-request-before-merge-review-1"
title: "Plan Review: Re-Test a Pull Request Before Its Merge Implementation Plan"
date: "2027-01-01T17:05:47+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
parent: "plan:2027-01-01-PP-1117-re-test-a-pull-request-before-merge"
target: "plan:2027-01-01-PP-1117-re-test-a-pull-request-before-merge"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "safety", "performance"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2027-01-01T17:12:51+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Re-Test a Pull Request Before Its Merge Implementation Plan

**Verdict:** REVISE

The core is sound. The turn cannot deadlock, every end of a watch frees it, and
the watch never merges a head that it did not check. The faults are around it: a
re-test that can never clear its own result, a landing that gets lost, a user who
is never asked to merge, and a hung call that stops the whole run.

The lenses were chosen without asking the user, as the brief demanded. Standards,
usability, documentation, database, security, compatibility and portability were
left out. Decisions D1 to D7 and the four wording changes were not reopened.

### Cross-Cutting Themes

- **A merge that the branch already holds** (flagged by: correctness, safety) —
  D1 and D2 together make an endless stale result.
- **A landing that nobody sees** (flagged by: correctness, safety) — `landed`
  passes over an item whose "ready" is not handled yet.
- **"The wait stands" is no proof that the user was asked** (flagged by:
  correctness, safety).
- **A hung `gh` call** (flagged by: safety, performance) — it holds the turn, and
  with it every merge.
- **No rule for a failed `retest.py` or `landed`** (flagged by: architecture,
  safety).

### Findings

#### Critical

None.

#### Major

- 🟡 **Correctness, Safety**: A merge that the branch already holds makes it stale
  for ever
  **Location**: D1, D2, Phase 2, `merged_since`
  `update` rebases onto a merge that is 40 seconds old and pushes. The run is
  created within D1's minute, so the merge counts. The next `update` has nothing
  to rebase, so no CI run starts, and the same end comes back. Phase 2 alone has
  no limit, so it would loop.
- 🟡 **Correctness, Safety**: A landing is lost for an item that is not `blocked`
  at that moment
  **Location**: Phase 5, `land_item`
  A's watch says "ready", B merges, and the coordinator handles B first. `landed`
  passes over A, and the user is then asked to merge a stale pull request. A hold
  or an open decision hides an item in the same way.
- 🟡 **Correctness, Safety**: An interruption in the first "ready" means that the
  user is never asked
  **Location**: Row `ready to merge`, D16
  The wait is written first. After a recovery the next "ready" finds it and says
  nothing.
- 🟡 **Safety, Performance**: A hung `gh` call holds the turn without limit
  **Location**: Phase 3, `GitHub`
  Only the merge has a time limit, and the watch tests its own only between
  polls.
- 🟡 **Architecture, Safety**: No path for a failed `retest.py` or `landed`
  **Location**: Rows 10 and `merged`
  Both wait 10 seconds for a record that a merging watch can hold for 60. The
  item then stays `running` with no watch and no line from the tick.
- 🟡 **Safety**: Two related pull requests can both be called ready
  **Location**: Phase 5
  The user merges both, as asked, before the coordinator sees the first.
- 🟡 **Architecture, Correctness, Safety**: "Do not merge yet" is sent where the
  item rules it out
  **Location**: "A watch that was started again for the user's merge"
  The item excludes a closed pull request, and the re-test limit has a message of
  its own.
- 🟡 **Code Quality**: `merge_when_allowed` exceeds ruff's limit for complexity
  **Location**: Appendix A
  Confirmed with the pinned ruff: C901, 11 over 10. `mise run check` would fail.
- 🟡 **Code Quality**: A missing or zero time ends as "checks failing"
  **Location**: `tested_at`
  The zero time minus a minute raises `OverflowError`, which nothing catches, so
  Python ends with 1 and `repair` follows.
- 🟡 **Code Quality**: `except OSError` also catches an unreadable run state
  **Location**: `judge_in_turn`
  The second judgement reads `state.json` inside the `try`, against D3.
- 🟡 **Test Coverage**: Four existing safety tests stay green but lose their
  subject
  **Location**: Phase 2
  The extra reading ends them before the code that they guard.
- 🟡 **Test Coverage**: The user-merge invariant holds vacuously
  **Location**: Phase 5
  The generated waits have no kind, so the function is false for every state.
- 🟡 **Test Coverage**: The test of an unreadable run state passes today
  **Location**: Phase 2
- 🟡 **Test Coverage**: No test for a run whose failed jobs were re-run after the
  merge
  **Location**: Phase 2, criterion 4

#### Minor

- 🔵 **Architecture, Correctness**: `--allowed` leaves the question that it
  answers for a second write, so one answer could count twice
- 🔵 **Architecture, Test Coverage**: The stale line is a contract between two
  scripts that no committed test joins
- 🔵 **Architecture**: The exception for sync commits is not where the watch is
  started
- 🔵 **Code Quality**: `retest.py` gives a traceback for a cut-off log line, and
  exits unlike `approval.py`
- 🔵 **Code Quality**: `judge` repeats what `checks_that_block` does; the
  condition for keeping the turn has no name
- 🔵 **Performance**: "Not at each poll" is untrue when the check fails
- 🔵 **Performance**: The poll of 60 seconds paces the turn
- 🔵 **Test Coverage**: The withdrawal test takes no turn, so it is no model for
  the killed watch without a required check
- 🔵 **Test Coverage**: The text of the second fetch stood after the push that it
  must precede

One more finding came from reading the plan against `/land-pr`: the second fetch
refreshes what the push compares with, so it could overwrite a commit that
somebody else pushed meanwhile.

### Strengths

- ✅ The turn is an `flock` that the merge command does not inherit. It is always
  taken before the record's lock, so there is no deadlock and nothing to clean up.
- ✅ The watch reads and judges the pull request again in its turn, and reads the
  approval once more under the record's lock.
- ✅ `carry-over` moves or ends the approval after a re-test, and the watch ends
  with 9 if neither happened.
- ✅ The rules for staleness need no input or output and are tested without a host.
- ✅ Each change of the record is one write, and doubt always means no merge.

### Recommended Changes

All findings were acted on in the plan, with one exception: the pace of the turn
stays at one try in each poll. A landing's watches each need one reading, so the
delay is minutes, and D9 is simpler. "Performance Considerations" now says so,
and states the worst case.

1. **Leave out merges that the branch holds**, by the host's comparison (D19).
2. **Make a landing visible to running watches**, with `check_again` (D20).
3. **Record that the user was asked**, with `asked_at` (D21).
4. **Give every `gh` call a time limit** (D22), and `retest.py` and `landed` the
   patience of a withdrawal (D23), with a rule for their failure.
5. **Correct the messages** to a waiting user, and ask for one merge at a time.
6. **Split `merge_when_allowed`**, catch only `HostError`, and refuse a missing
   time.
7. **Adapt the four tests**, and add the missing ones.

## Per-Lens Results

### Architecture

**Summary**: The structure is sound. The weak spots are where script and document
meet.

**Findings**: 2 major (the message rule; no path for a failed command), 3 minor
(the stale line as an untested contract; the place of the sync exception;
`--allowed` and its question).

### Code Quality

**Summary**: The listings are readable, with one home for each rule. Error
handling at the edges is weaker.

**Findings**: 3 major (complexity; the zero time; the wide `except`), 3 minor
(faults of `retest.py`; repeated work in `judge`; the condition for the turn).

### Test Coverage

**Summary**: Most new tests are concrete and fail first. The claim about the
existing tests was incomplete.

**Findings**: 4 major (tests that lose their subject; the vacuous invariant; the
test that passes today; the re-run), 3 minor (no joined test; the withdrawal
test; the order of the second fetch).

### Correctness

**Summary**: The turn is right on every path. The faults are in the hand-offs
around the watch.

**Findings**: 3 major (the lost landing; the silent first "ready"; the endless
re-test), 2 minor (the message for a closed pull request; `--allowed`).

### Safety

**Summary**: The merge path fails towards not merging. No sequence was found in
which the watch merges an unapproved commit.

**Findings**: 6 major (the endless re-test; the silent first "ready"; the lost
landing; no rule for a failed command; the hung call; two ready at once), 1 minor
(the message for a closed pull request).

### Performance

**Summary**: About 35 to 40 short calls for a run of 30 items, far below the
host's limits and never under the record's lock.

**Findings**: 1 major (the hung call), 2 minor (the cost of a failing check; the
pace of the turn).

## Re-Review (Pass 2) — 2027-01-01

**Verdict:** REVISE

Two readers covered correctness with architecture, and safety with test coverage.
The code-quality findings were checked with ruff and a set of scenarios, and the
performance findings against the new text.

### Previously Identified Issues

- ✅ All major findings of pass 1 — Resolved
- ✅ All minor findings of pass 1 — Resolved, or accepted as named above

### New Issues Introduced

- 🟡 **Correctness, Safety**: `continue` sets an item `blocked` beside its own wait
  for the user's merge, so a take-back loses the second look — resolved by D24
- 🟡 **Correctness**: A wait that keeps its `asked_at` after "do not merge yet"
  silences the next "ready" — resolved in D21: `asked_at` goes first
- 🟡 **Correctness**: The question at the limit has the same words each time, so a
  recovery could take an old answer — resolved by D25
- 🟡 **Safety**: After a conflict in the second rebase no fetch precedes the push —
  resolved: the fetch is made again
- 🟡 **Safety**: "Start again at step 1" could still overwrite an outside commit —
  resolved: it is taken in or passed back
- 🔵 **Safety**: The time limit ended a watch on a slow log — resolved in D22
- 🔵 **Test Coverage**: No test of the longer patience — added

### Assessment

The turn and the merge path held. The new faults were all in the record around
the user's wait, and in the text of `update`.

## Re-Review (Pass 3) — 2027-01-01

**Verdict:** COMMENT

### Previously Identified Issues

- ✅ All findings of pass 2 — Resolved

### New Issues Introduced

- 🔵 **Correctness**: A "ready" beside a wait without `asked_at` could leave the
  item `running` — resolved in the row
- 🔵 **Safety**: The wait for an item's own merge could silence the request to
  merge its deferred file — resolved: that request is never silent

### Assessment

No major finding is left, and the plan is ready to implement. The corrected
listings apply to today's files and pass ruff. The new behaviour was tried in
scenarios with a fake host. Pytest was not at hand, so the three suites have not
run against the corrected form: Phase 1 to 5 must show that.
