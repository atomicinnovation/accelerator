---
type: "work-item"
id: "PP-1087"
external_id: "PP-1087"
aliases: ["draft-87wpm5"]
title: "Non-Interactive Depth Choice for explore-pr"
date: "2026-12-28T18:09:17+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "done"
kind: "story"
priority: "medium"
tags: []
last_updated: "2026-12-30T08:26:11+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
relates_to: ["work-item:PP-1092", "work-item:PP-1098", "work-item:PP-1102", "work-item:PP-1103"]
---
# PP-1087: Non-Interactive Depth Choice for explore-pr

**Kind**: Story
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Let `explore-pr` take its depth (quick, standard or deep) as a `--depth`
argument, so that a coordinator can choose it from the pull request's size and
risk and the skill does not ask for it. `land-pr`, the first such caller,
passes its choice that way.

## Context

A coordinator is a Claude Code session that takes many work items through the
Accelerator skills, running each step in a fresh subagent, often for days with
nobody at the keyboard. A skill that stops to ask a question stalls such a run.

`explore-pr` (`.claude/skills/explore-pr/SKILL.md`) builds a review page, also
called a review deck, for a pull request. After its reconnaissance it asks one
question set covering goal, depth, interactive views and delivery, and
recommends a depth. It says to "skip any question the arguments answer", and it
already understands a depth given in free text, such as "just a quick page". Its `argument-hint` is only
`[PR number or URL] [optional focus]`, though, so a caller has no defined form
for the depth, no guarantee that its words are read as one, and no error when
they are not.

The first caller now exists. `land-pr`, the orchestration skill that prepares a
pull request for merge, invokes `/explore-pr <n>` in its own subagent, whose
instructions tell it to answer the question set itself instead of asking the
user. They fix the rules for goal, views and delivery, and choose the depth
from the change's size and risk. That works today only because one agent holds
both skills' instructions and settles the conflict between "ask" and "do not
ask" for itself. A defined argument settles the depth, the choice that varies
most between pull requests.

## Requirements

- `explore-pr` accepts `--depth quick|standard|deep` together with the pull
  request and the optional focus, and shows it in its `argument-hint`.
- When `--depth` is given, the skill does not ask the depth question. It uses
  the given depth throughout (passes, chapters, views and commit export), even
  when its reconnaissance would have recommended another. The one exception is
  an existing workspace that records a depth, below.
- `--depth` wins over a depth implied by free text in the same arguments.
- The word after `--depth` is always its value. A missing or unknown value, or
  the form `--depth=<value>`, stops the skill before it does any work, with a
  message that lists the valid values.
- When the pull request already has an `explore-pr` workspace (the directory of
  data the page is built from) with a recorded depth, that depth stands. If
  `--depth` or free text names another, the skill says so and carries on at the
  recorded depth. A workspace with no recorded depth takes the given one.
- Without `--depth`, the choice of depth for a new page is unchanged, including
  depth given in free text. The delivery question changes for every run, as
  decided under Open Questions.
- `land-pr` passes the depth it chooses as `--depth`. Its existing rule stays
  and now names the depths: `quick` for a small, mechanical change; `deep` for a
  large, cross-cutting or risky one; `standard` otherwise. It answers the other
  questions as it does today.

### Out of scope

- Arguments for goal, views or delivery, and the offer to run `review-pr`
  first. `land-pr`'s instructions already settle these for its own runs.
- Rebuilding an existing page at another depth.

## Acceptance Criteria

Each criterion assumes a pull request with no `explore-pr` workspace, unless it
says otherwise. "The depth table" is the table of Quick, Standard and Deep in
step 3 of `explore-pr`'s `SKILL.md`; steps 4 to 7 define the commit export,
chapters, passes and custom views. A standard or deep run may be stopped once
its last tests-and-records pass is launched and its custom views are chosen: the
finished page is not needed as evidence. The deep run may stop one
tests-and-records pass short of that (see the decision under Open Questions).

- [x] Given `/explore-pr <n> --depth <d>` for each `<d>` of `quick`, `standard`
      and `deep`, when the skill runs, then it does not ask about depth, still
      asks about goal (and, at `standard` and `deep`, interactive views), asks
      about delivery when there is a choice and otherwise states what it will
      do, and writes `"depth": "<d>"` to the workspace's `explore.json`.
- [x] Given `--depth quick`, when the skill runs, then it spawns no subagents,
      plans one to four chapters, and neither exports commits nor builds a
      custom view.
- [x] Given `--depth standard` or `--depth deep`, when the skill runs, then it
      spawns one design pass, two or three reading passes (standard) or three
      to five (deep), and one tests-and-records pass after each reading pass,
      and it keeps to that depth's chapter count (four to seven, or five to
      nine) and to the custom views its row in the depth table allows.
- [x] Given a pull request under 800 added production lines with no risky
      operation, for which the depth table recommends quick, when the skill
      runs with `--depth standard`, then `explore.json` records `standard` and
      the skill does not ask for the depth to be confirmed.
- [x] Given `/explore-pr <n> --depth standard error handling`, when the skill
      runs, then it uses the standard depth and takes "error handling", without
      the argument, as the focus.
- [x] Given `/explore-pr <n> just a quick page --depth deep`, when the skill
      runs, then it uses the deep depth.
- [x] Given `--depth` with an unknown value (`vast`, `3` or `Quick`), when the
      skill starts, then it stops before any `gh` command, workspace or
      subagent, with a message that names the value and lists `quick`,
      `standard` and `deep`. Given `--depth` with no value, then it stops at the
      same point and says that the value is missing, with the same list. Given
      `--depth=deep`, or `--depth` twice, then it stops there too, with the same
      list.
- [x] Given a workspace whose `explore.json` records one depth, when the skill
      runs with `--depth` naming another, then it names both depths, says that
      the recorded one stands, leaves the recorded value as it was, and does
      any further work at the recorded depth: with `quick` recorded and
      `--depth deep` given, it spawns no subagents and exports no commits.
      Given a workspace that records no depth, or one that is not `quick`,
      `standard` or `deep`, then the given depth is used and recorded.
- [x] Given `/explore-pr <n>` with no depth in its arguments, when the skill
      runs, then it asks the depth question with a recommended option. Given
      `/explore-pr <n> just a quick page`, then it takes the quick depth
      without asking.
- [x] Given the step of `land-pr` that builds the review deck, when it is read,
      then it invokes `/explore-pr <n> --depth <chosen depth>`; gives `quick` to
      a small, mechanical change, `deep` to a large, cross-cutting or risky one
      and `standard` to the rest; and keeps its other answers: a merge decision
      as the goal, the views the skill recommends for the depth, and a hosted
      page when the session can publish one, otherwise a standalone file.
- [x] `explore-pr`'s `argument-hint` contains `--depth quick|standard|deep`.
- [x] `explore-pr`'s `evals/evals.json` has a case for a given depth, one for a
      depth that contradicts free text, one for an unknown value, one for a
      missing value and one for an existing workspace with another depth. Each
      has been run once with its assertions met, the pull request's description
      lists each result, and `uv run pytest .claude/skills/explore-pr/tests`
      passes.

## Open Questions

None is open. The user decided:

- 2026-12-30, the user decided (Q3, option A): one standard and one deep run on
  a small merged pull request, stopping to ask before all runs together pass
  $120.
- 2026-12-30, the user decided (D35, option A): the deep run stands as it is,
  with no further spend. It launched its design pass, three reading passes and
  two of its three tests-and-records passes, then reached its cost cap, so the
  third was not seen. The skill gives standard and deep the same instruction to
  launch these passes, this item does not change it, and the standard run
  launched one for each of its reading passes.
- 2026-12-30, the user decided (D36, option A): the skill asks about delivery
  when there is a choice, and otherwise states what it will do. No run could
  show the question, because publishing was forbidden in the tests; each run
  that agreed the page's shape stated a standalone file instead.

The coordinator decided the rest:

- 2026-12-30: Only the depth gets an argument.
- 2026-12-30: An existing workspace keeps its recorded depth when `--depth`
  names another, and the skill says so.
- 2026-12-30: `--depth` given twice is refused like any other bad value.
- 2026-12-30: A recorded depth that is not `quick`, `standard` or `deep` counts
  as no recorded depth.

## Dependencies

- Blocked by: none
- Blocks: none
- Related: PP-1102 (done) landed `land-pr`, the caller this item changes.
  PP-1092 proposes one decision-involvement setting for the plugin's skills
  under `skills/`. As written it does not cover `explore-pr`, a repo-local
  skill, so neither item waits for the other. PP-1098 (done) dealt with the
  permission prompts an unattended run can meet; this item removes only the
  depth question. PP-1103 trials the orchestration skills end to end, including
  `land-pr` running `explore-pr`, and can run before or after this item.

## Assumptions

- "The review deck skill" in the source is `explore-pr`.

## Technical Notes

**Size**: S — edits to the prose of two skill documents (`explore-pr` and `land-pr`), new evals and static document tests; no script changes

- `explore-pr` is a repo-local skill under `.claude/skills/explore-pr/`, not a
  shipped plugin skill under `skills/`.
- `SKILL.md` is at its line limit: `tests/test_documents.py` asserts at most
  363 lines, and it has 363. New wording has to replace old wording
  or go into a file under `reference/`.
- Where depth acts in `SKILL.md`: step 3 holds the question, its table and the
  views question; step 4 records the depth in `explore.json` and decides the
  commit export; step 5 sets the chapters; steps 5 and 6 the passes; and step 7
  the custom views.
- `scripts/build.py` already reports an unknown `depth` in `explore.json`, but
  only at build time, after the reading is done.
- The static checks of `SKILL.md` are in `tests/test_documents.py`; the
  behavioural cases are in `evals/evals.json`, where case 4 already takes
  "just a quick page" as the quick depth.
- Nearest precedent for the form: `--crawler code|runtime|hybrid` in
  `skills/design/inventory-design/SKILL.md:9`. `research-topic` has a
  `--depth N` too, but it takes a number.

## Drafting Notes

- The source asks only for depth, so the other three questions are out of scope
  rather than a requirement.
- `land-pr` landed after this item was drafted. It is included because without
  it no caller would use the argument.
- `--depth` takes words here and a number in `research-topic`. The skills are
  separate, and the words are `explore-pr`'s own names for its depths.

## References

- Source: `~/.local/share/accelerator/coordinator/skill-design/core-skill-improvements.md` (item 6)
- Related: PP-1092, PP-1098, PP-1102, PP-1103
