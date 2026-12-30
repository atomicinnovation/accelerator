---
type: "pr-review"
id: "380-review-3"
title: "[PP-1109] Build the first round of user feedback into the orchestration skills (phases 1 to 6)"
date: "2026-12-30T10:42:38+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:380"
relates_to: ["pr-review:380-review-1", "pr-review:380-review-2"]
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "safety", "test-coverage", "documentation"]
review_number: 3
pr_number: 380
tags: ["skills", "orchestration"]
last_updated: "2026-12-30T10:42:38+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #380 - [PP-1109] Build the first round of user feedback into the orchestration skills (phases 1 to 6)

**Verdict:** COMMENT

This third review covers only the changes from `f712f9f2` to `ecb60060`. It asks one question: is this safe to merge and to use in a supervised trial? **Yes.** There are no critical or major findings, and three minor ones. Each minor finding needs an interruption between two commands, a deferral dropped late, or a hand-over while work still runs.

### The Five Checks

| Check | Result |
|---|---|
| A merge the user did not approve, or that should be held | The watch withheld every merge that its record forbids, also when the record changed just before the merge. One gap: an approval that should have ended survives an interruption between two writes (finding 1). |
| Two agents or watches on one item, or an item that nobody moves | None found in the scripts. A hand-over while work runs can give an item two agents (finding 3). |
| A record that `recover` or the tick makes worse | None found. A second `recover` changes nothing. |
| A generated-state test that cannot fail | None found. Each of the four invariants tested there was broken in several ways, and those tests failed. |
| Text and script that disagree | The three findings are in the text. The scripts do what their documentation says. |

### Precautions for the Trial

- When a pull request was closed or an approval withdrawn, and the session stopped at that moment, ask for the approval again before the next watch.
- Before a fresh session resumes the run, let running agents and watches finish, or stop them, in the old one.
- To drop a deferral that is already on hold, unset the `unstacking` holds of its dependents too.

### Strengths

- ✅ The decision to merge is one function that the watch calls at each poll and again as its last act before the merge.
- ✅ A record that cannot be read, a missing level and an unknown record key all end without a merge.
- ✅ The tick, `recover` and the report share one definition of what a record means.
- ✅ `recover` and `continue` decide and write under one lock.

### How This Was Checked

Everything ran on a scratch copy with a stand-in for `gh`. No real pull request was watched or merged.

- **Tests**: all 519 tests of the three suites pass.
- **Broken rules**: 44 rules were broken, one at a time. The generated-state tests caught 35. Other tests of the suites caught the remaining 9, which include both reads of the record in `watch_pr.py`.
- **More states**: a wider sweep than the one in the tests, with every status and step for the lower item too, found no item without a line, no early watch and no false `moving` or `finished`. It left out records that are `landed` with an earlier next step, as one of the tests does; `recover` puts those right.
- **Whole runs**: 600 random runs of two items used the real state functions and a model of the coordinator that follows the text, with a crash possible before each write. 598 ended well. Two merged on an approval that had been withdrawn; the one that was traced is finding 1. The same model failed on four of seven broken copies. The other three were breaks it cannot show.
- **Real commands**: `watch_pr.py` and `run_state.py` were run through 19 scenarios. In three of them a decision, a withdrawal of merge authority or a demand for review arrived just before the merge.

Not checked: a real session that follows the text, a real GitHub merge or merge queue, and the deferral steps as whole runs (they were read, and single states were run). The reviewer worked through the lenses directly and started no separate review agents.

## Inline Comments

### `.claude/skills/orchestrate-work/reference/involvement-levels.md:51-52` — An interrupted withdrawal keeps the old approval
**Severity**: minor | **Confidence**: high | **Lens**: correctness, safety

The text sets `open_decision` first and unsets `approved` in a second command. The row for watch status 4 (closed) in `SKILL.md`, line 273, has the same two writes. If the session stops between them, the record keeps an approval that has ended.

Failing states, run on a copy at level 3:

- `{status: blocked, next: L7, open_decision: "closed: what now?", approved: true}`: `recover` prints `ask a`. The user reopens the pull request and answers. After `continue` and the end of the decision, the tick prints `watch a`, not `approval a`, and the watch merges.
- `{status: running, next: L7, open_decision: "not yet", approved: true}`: the same, once the decision ends.

**Impact**: The pull request merges on an approval that the user withdrew, or that the closing ended. It is minor because the session must stop between two commands, the user is asked in between, and the recovery text says never to take an approval from an earlier record. No script enforces that sentence.

**Suggestion**: Write both in one `set`, in both places: `items/<key>/open_decision '<question>' items/<key>/approved false`. Run on a copy, the tick then prints `approval a`.

---

### `.claude/skills/orchestrate-work/reference/scheduling.md:252-253` — A deferral dropped late leaves its dependents to be unstacked
**Severity**: minor | **Confidence**: medium | **Lens**: correctness

This new rule unsets only the `on_hold` of the item itself. When it is set, step 3 has already held each item stacked on it with the reason `unstacking`.

Failing state, run on a copy: A is `{ready, L7, on_hold: deferral}` and B is `{ready, L7, stacked_on: a, on_hold: unstacking}`. The user drops the deferral. The next tick prints `watch a` and still `held b unstacking`. Its instruction is to go on at step 4, which leads to "Unstacking": B's branch is moved off A, and its `stacked_on` is unset. The tick then prints `watch a` and `watch b` together.

**Impact**: B can merge before A, although it was built on A. At levels 1 and 2 without PR review, nobody is asked first. It needs a deferral dropped after its holds are set, and a coordinator that follows the `held` line to the letter.

**Suggestion**: Say that the holds with the reason `unstacking` that this deferral set are unset too, the item's own last. Or limit this rule to a deferral that has no hold yet, and send the rest to "Taking a deferred item back".

---

### `.claude/skills/orchestrate-work/reference/recovery-and-hand-over.md:34-35` — A hand-over can put two agents on one item
**Severity**: minor | **Confidence**: medium | **Lens**: safety

This says that after a hand-over every subagent and watch of the old session is gone. "Hand-over", step 1, allows the opposite: "Wait for the subagents running now to return, or note their agent ids". It also names a running watch as a good moment to hand over. The old session may still be open then, with its background work going on. This sentence is older than the changes under review, but it decides how the new `recover` is called.

Failing state, run on a copy: `{a: running at L7, b: running at W9.1}`, both still at work in the old session. The new session runs `recover` without `--live`. It prints `resume b W9.1`, and the tick prints `watch a`. Item B then gets a second agent in the same workspace. Both watches of A ran to the end; only one merge was sent.

**Impact**: Two agents change the same files and push the same branch. The second watch does little harm, since both read the record and name the head they merge.

**Suggestion**: In "Hand-over", step 1, wait for the subagents to return, with no alternative, and stop each watch and set its item `ready`. Or have the new session wait until the work named under "In flight" has ended.

---

## Per-Lens Results

### Correctness

**Summary**: The scripts hold their rules for every record tried. Findings 1 and 2 are sequences in the text.

### Safety

**Summary**: The watch withholds a merge at each poll and just before it merges. Findings 1 and 3 need an interruption or an early hand-over.

### Test Coverage

**Summary**: All 44 broken rules were caught, 35 of them by the generated-state tests. No findings.

### Documentation

**Summary**: Text and scripts agree on the lines of the tick and of `recover`, on exit status 8 and on what ends a watch. The three findings above are gaps in the sequences the text describes.

---
*Review generated by /accelerator:review-pr*
