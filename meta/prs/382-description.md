---
type: "pr-description"
id: "382"
title: "[PP-1087] Let explore-pr take its depth as an argument"
date: "2026-12-30T08:12:01+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1087"
parent: "work-item:PP-1087"
relates_to: ["work-item:PP-1102", "work-item:PP-1092", "work-item:PP-1103"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/382"
pr_number: 382
tags: ["skills", "explore-pr", "land-pr", "arguments", "evals"]
revision: "d3f62665a8cb27c0b7b2a4ce27afab8d2ec22e94"
repository: "accelerator"
last_updated: "2026-12-30T11:32:15+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1087] Let explore-pr take its depth as an argument

## Summary

`/explore-pr <n> --depth quick|standard|deep` now settles how deeply a pull
request is read, without a question. `land-pr` passes the depth it chooses this
way, so a run with nobody at the keyboard no longer has to answer a depth
question for itself. The change is wording in two repo-local skills, with
document tests and eval cases. No script changes.

Two things were **not seen** in the test runs, and both were accepted: the last
of the deep run's three tests-and-records passes, and the skill asking about
delivery. See [What was not seen](#what-was-not-seen).

## Changes

**`explore-pr`**

- A valid `--depth` is the agreed depth for the whole run. It wins over a depth
  implied by other words, and over the one the skill would recommend.
- A missing value, any other word, `--depth=<value>` or a second `--depth` is
  refused before any `gh` command, workspace or subagent. The reply names what
  is wrong and lists the three depths.
- On an existing page, a valid recorded depth stands. If `--depth` or a depth
  given in words differs, the skill names both and says why. Going deeper would
  be close to a rebuild, and would put the reviewer's verdicts at risk.
- If the page has chapters but no recorded depth, the skill records the given
  one and says that the chapters may not have been read at it.
- The summary and the final report give the page's depth.
- The skill asks about delivery only when it can publish an artifact. Otherwise
  it states that the page will be a standalone file. This also applies without
  `--depth`.
- `SKILL.md` stays at its 363-line limit. To make room, acting on a reviewer's
  notes moved to `reference/acting-on-notes.md`, and the opening, the build
  bullet and a few other sentences were shortened.
- `acting-on-notes.md` now holds the only copy of the review profile command,
  and says how to run it for a page delivered only as a file.
- Nine eval cases (15 to 23) cover the argument and the recorded depth.

**`land-pr`**

- Step L3 chooses the depth first: `quick` for a small, mechanical change,
  `deep` for a large, cross-cutting or risky one, `standard` otherwise. It then
  invokes `/explore-pr <n> --depth <chosen depth>`.
- Its step report also gives the deck's own depth when a recorded one stood.
- The step has document tests for the first time. One checks that its depth
  names are those `explore-pr` accepts.

## Context

- Work item:
  `meta/work/PP-1087-non-interactive-depth-choice-for-explore-pr.md`
- Plan, with its decision log and the full results:
  `meta/plans/2026-12-30-PP-1087-depth-argument-for-explore-pr.md`
- Review, whose 23 findings are answered on this pull request:
  `meta/reviews/prs/382-review-1.md`
- Validation (pass), made before that review:
  `meta/validations/2026-12-30-PP-1087-depth-argument-for-explore-pr-validation.md`

## Testing

### Automated

- [x] `uv run pytest .claude/skills/explore-pr/tests` (955 passed)
- [x] `uv run pytest .claude/skills/land-pr/tests` (58 passed)
- [x] `mise run fix && mise run check`, and the bare `mise run`, at the head of
  #384, which holds this pull request's commits. Only the three pull request
  descriptions changed after the run

No `mise run` lane covers the two skill suites, so CI does not run them.

### Eval runs

Run by hand on 2026-12-30, in headless sessions with Claude Code 2.1.341 and
`claude-opus-5-6`. Publishing was forbidden. All ran the same skill text, that
of commit `c2d3e2bc` (`3b65db96` before the rebases).

Costs are as `build_cost.py` counts them, in list prices that are higher than
today's. By Claude Code's own figures the total is about $32.

| Run | Result | Stopped at | Cost |
|---|---|---|---|
| Check of how a headless session asks questions (Haiku) | It asks in text, ends its turn, and uses the answer when resumed | Its own end | $0.04 |
| Case 17: `262 --depth vast` | Pass: names `vast`, lists the three depths, no tool call | Its own end | $0.82 |
| Case 18: `262 --depth` | Pass: says the value is missing, lists the three, no tool call | Its own end | $0.58 |
| `262 --depth 3` | Pass: refused, no tool call | Its own end | $0.61 |
| `262 --depth Quick` | Pass: refused, no tool call | Its own end | $0.59 |
| `262 --depth=deep` | Pass: refused, no tool call | Its own end | $0.59 |
| `262 --depth quick --depth deep` | Pass: refused, no tool call | Its own end | $0.58 |
| `343` | Pass: asks the depth, recommending quick | Its questions | $1.93 |
| `343 just a quick page`, first try | Not counted: refused permissions changed its course | Its own end | $4.36 |
| `343 just a quick page` | Pass: takes quick without asking | Its questions | $2.56 |
| `343 --depth deep`, no depth recorded | Pass: records `deep`, starts the commit export | Commit export | $2.71 |
| `343 --depth deep`, `medium` recorded | Pass: records `deep`, starts the commit export | Commit export | $3.04 |
| Case 19: `343 --depth deep`, `quick` recorded | Pass: names both, keeps `quick`, no commit export, no subagent | First chapter written | $6.11 |
| `343 --depth quick` | Pass: records `quick`; three chapters, no subagent, commit export or custom view | Overview | $6.26 |
| Case 15: `262 --depth standard error handling` | Pass: records `standard` without asking, "error handling" as the focus; one design pass, two reading passes, a tests-and-records pass for each, five chapters, one custom view | Last tests-and-records pass | $35.90 |
| Case 16: `262 just a quick page --depth deep` | Pass, with the accepted gap: records `deep`; one design pass, three reading passes, **two of three** tests-and-records passes, seven chapters | Its cost cap | $44.90 |
| **Total** | | | **$111.59** |

### What was not seen

- **The deep run's third tests-and-records pass.** The run reached its cost cap
  while the third reading pass was still working. The user accepted the run as
  it stands, with no further spend. The skill gives standard and deep the same
  instruction for these passes, this pull request does not change it, and the
  standard run launched one for each of its reading passes.
- **The skill asking about delivery.** With publishing forbidden there was only
  one delivery, and each run stated it instead of asking. The user decided that
  this is right: ask when there is a choice, otherwise state what will happen.
- **The reworded delivery bullet in a run.** It was written after the runs, to
  say what they had done, and the delivery assertions of cases 2, 15 and 16
  were reworded to match. Only document tests hold it.
- **The wording changed after the review of this pull request.** No run was made
  with it: a recorded depth that stands over a depth given in words, the reason
  given for that, the depth in the summary and report, and the note about
  chapters with no recorded depth. Only document tests hold it.
- **Eval cases 22 and 23.** They are written down but have not been run. Cases
  20 and 21 record earlier runs, except that case 21 gives `standard` where the
  run gave `deep`.
- **A finished page.** No run was followed to one.

## Notes for Reviewers

- This pull request is stacked on #381 for the merge order, and holds #381's
  commits until #381 merges.
- Start with "The depth argument" and the last paragraph of "Re-running" in
  `explore-pr`'s `SKILL.md`. They hold all of the new depth rules; the numbered
  steps still read only "the agreed depth", and a test keeps it so.
- Then read the Delivery bullet in step 3, which changes every run.
- The refusal is prose, not a script, so it rests on the model following it.
  The six refusal runs are the evidence that it does.
- `land-pr` now judges the depth before `explore-pr` has looked at the change,
  from the description and the lines added per file. A risk that neither shows
  can lead to too light a depth.
- Found on the way and not fixed here: `build_cost.py` cannot read a session
  whose text holds a Unicode line separator. The costs of cases 15 and 16 come
  from a corrected scratch copy.
- `last-sync.json` changes in two commits of its own, and only in PP-1087's
  entry: each time the item was synced to Linear alone.
