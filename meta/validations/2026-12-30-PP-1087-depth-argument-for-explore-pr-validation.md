---
type: "plan-validation"
id: "2026-12-30-PP-1087-depth-argument-for-explore-pr-validation"
title: "Validation Report: A Depth Argument for explore-pr Implementation Plan"
date: "2026-12-30T08:10:22+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
parent: "plan:2026-12-30-PP-1087-depth-argument-for-explore-pr"
target: "plan:2026-12-30-PP-1087-depth-argument-for-explore-pr"
tags: ["skills", "explore-pr", "land-pr", "arguments", "evals"]
last_updated: "2026-12-30T08:25:41+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: A Depth Argument for explore-pr Implementation Plan

### Implementation Status

✓ Phase 1: explore-pr takes --depth - Fully implemented
✓ Phase 2: land-pr passes the depth - Fully implemented
✓ Phase 3: Run the cheap eval cases and finish - Done, apart from listing the
  results in the pull request's description, which does not exist yet.
  Added on 2026-12-30, after this report: the description now lists them
✓ The standard and deep runs - Done, with one gap the user accepted

### Automated Verification Results

After the rebase onto `main@origin` and the last change to the skill:

✓ `uv run pytest .claude/skills/explore-pr/tests` (946 passed), including both
  assertions of the 363-line limit
✓ `uv run pytest .claude/skills/land-pr/tests` (57 passed)
✓ `mise run fix && mise run check` exit 0, and the fix changed no file

The bare `mise run` passed before the rebase. The skill documents, evals and
tests changed since then are in no `mise run` lane.

### How the runs were checked

Each run's session file was read again: the arguments, the skill that was
loaded, every tool call, the subagents spawned, the questions, and what was
written to `explore.json`.

| Runs | What the session files show |
|---|---|
| The six refusals | No tool call; the reply names the value or the fault, and lists the three depths |
| `343` and `343 just a quick page` | The first asks the depth and recommends quick; the second takes quick and asks only the goal |
| `343 --depth deep` over no depth, and over `medium` | `deep` written to `explore.json`; the commit export started |
| 19 | `quick` kept, both depths named, no commit export, no subagent, first chapter written by the skill itself |
| `343 --depth quick` | `quick` recorded; three chapters, no subagent, no commit export, no custom view |
| 15 | `standard` recorded, not asked or confirmed, focus "error handling"; one design pass, two reading passes and two tests-and-records passes; five chapters, one custom view |
| 16 | `deep` recorded over "just a quick page"; one design pass, three reading passes and two tests-and-records passes; seven chapters |

The ledger's costs add up to the plan's $111.59.

### Code Review Findings

#### Matches Plan:

- `--depth` is settled in one section ahead of "Initial response", and no
  numbered step mentions it.
- The recorded-depth rule is in "Re-running", and `re-running.md` extracts at
  the agreed depth.
- `land-pr`'s step L3 chooses a named depth first, invokes the skill once with
  it, and keeps its other answers.
- What was cut from "Reading notes back" is in `reference/acting-on-notes.md`.
- Every Decision Log anchor (D1-D9) is on exactly one line of its file, and
  every test it names exists.

#### Deviations from Plan:

- The plan expected every run to ask about delivery. None did: with publishing
  forbidden there was one delivery, and each run stated it. The user decided
  that the skill asks when there is a choice and otherwise states what it will
  do. The delivery bullet of step 3, and the assertions of cases 2, 15 and 16,
  were reworded after the runs, with two tests written first.

#### Potential Issues:

- **Not seen: the third tests-and-records pass of the deep run**, which reached
  its cost cap first. The user accepted this. Step 6 gives standard and deep
  the same instruction, and this change does not touch it.
- **Not seen: the skill asking about delivery**, because no run could publish.
- **Not run: the reworded delivery bullet.** The user allowed no further paid
  runs. Only document tests hold it.

### Manual Testing Required:

None before the merge. The first deck that `land-pr` builds in a session that
can publish will show the delivery question for the first time.

### Recommendations:

- List each run's result and cost in the pull request's description, then tick
  the last criterion.
- Fix `scripts/build_cost.py` separately: it splits a session on Unicode line
  separators inside a JSON string.
