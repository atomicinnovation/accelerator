---
type: "codebase-research"
id: "2026-12-29-PP-1087-depth-argument-for-explore-pr"
title: "A depth argument for explore-pr"
date: "2026-12-30T02:42:14+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1087"
parent: "work-item:PP-1087"
relates_to: ["codebase-research:2026-12-04-explore-pr-review-deck-effectiveness", "codebase-research:2026-12-29-PP-1098-where-the-skill-script-gate-and-its-tests-live"]
topic: "A depth argument for explore-pr"
tags: ["research", "codebase", "skills", "explore-pr", "land-pr", "arguments", "evals"]
revision: "61531f08cca8631553f1cd9ee93fde560b4e5544"
repository: "accelerator"
last_updated: "2026-12-30T02:42:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# A depth argument for explore-pr

**Date**: 2026-12-30T02:42:14+00:00
**Author**: Toby Clemson
**Git Commit**: 61531f08cca8631553f1cd9ee93fde560b4e5544
**Branch**: jj workspace `explore-pr-depth` (no bookmark)
**Repository**: accelerator

## Research Question

PP-1087 gives `explore-pr` a `--depth quick|standard|deep` argument and has
`land-pr` pass it. Where is the depth asked for, chosen, recorded and used
today? How do skills read and refuse arguments? What does the 363-line limit
leave room for? What do the new eval cases need and cost? Does the skill
script gate matter?

Paths below are relative to `.claude/skills/explore-pr/` unless they start
with another directory. `SKILL.md` alone means `explore-pr`'s.

## Summary

- **The change is prose, tests and evals; no script needs to change.** The
  item's account of the code is right, with a few gaps listed under
  "Differences from the item".
- **`explore-pr` has no argument parsing.** The model reads the raw text.
  The only rule is "Skip any question the arguments answer"
  (`SKILL.md:157-158`), which comes after the reconnaissance, so the refusal
  of a bad value needs a new place ahead of step 1.
- **No skill found here refuses a bad enumerated flag in prose.** The nearest
  precedents cover the form and the refusal separately.
- **The rule for an existing workspace must be in `SKILL.md`.**
  `reference/re-running.md` is read only when the head has moved.
- **Room must be made by cutting or moving text.** The prose is already
  wrapped as tightly as 80 columns allow. The new rules need about 13 to 15
  lines; "Reading notes back" is the best source.
- **The evals have no runner.** Three of the five new cases can be cheap.
  The costly part is the separate criterion that follows a standard and a
  deep run through their passes.

## Decisions already made

The coordinator settled the item's two open questions on 2026-12-30. The
planner records them in the plan.

- **Q1**: only the depth gets an argument.
- **Q2**: on an existing page, `--depth` keeps the recorded depth and says so.

## Detailed Findings

### Where the depth acts

| Stage | Place | What it does |
|---|---|---|
| Recommended | `SKILL.md:151-153` | The reconnaissance summary ends with the recommended depth |
| Asked | `SKILL.md:157-158`, `:161-169` | One question set; the depth table gives each depth's use and contents |
| Shapes another question | `SKILL.md:175` | No views question at quick depth |
| Recorded | `SKILL.md:182-183`; `reference/content-model.md:704` | "the agreed depth" goes into `explore.json` at the start of step 4 |
| Used: commits | `SKILL.md:200-202` | Skipped at quick, and at standard above about 50 commits |
| Used: chapters | `SKILL.md:208-210` | One to four, four to seven, five to nine |
| Used: passes | `SKILL.md:219-221`, `:228-238` | None at quick; the table's numbers otherwise |
| Used: custom views | `SKILL.md:251-252` | None at quick, at most one at standard |
| Used: streaming | `reference/streaming.md:3-8` | Quick publishes once |
| Used: word cap | `scripts/build.py:2752`, `:905-906`; `reference/content-model.md:385-391` | 8,000, 20,000 or 30,000 words |
| Used: pass allowance | `reference/reading-pass-brief.md:6` | 70% of the depth's word cap, shared between passes |
| Checked | `scripts/build.py:2846-2862` | Names an unknown depth, at build time only |

Every use reads "the agreed depth", so a given depth can become the agreed
depth in one place, and steps 4 to 7 need no edits.

The unknown-depth message in `build.py` is a warning only in a deck that uses
passages; in a deck of stops alone it is a note (`build.py:2866`,
`reference/content-model.md:393-397`). Its wording, "give quick, standard or
deep", is pinned by `tests/test_word_budgets.py:222` and is a good model for
the skill's message.

### Callers

`land-pr` is the only skill that invokes `/explore-pr`, in step L3
(`.claude/skills/land-pr/SKILL.md:106-118`). It already chooses a depth, but
as "the lightest", "the deepest" and "the middle depth", which it maps onto
"the depths the skill offers" (`:109-113`). The edit names the three depths and
changes the invocation at `:107`; goal, views and delivery stay (`:108`,
`:114-116`).

- L3 also says "Say in the step report which you chose and why" (`:113`).
  When a recorded depth stands, the depth chosen is not the depth of the
  deck, so the report should give the deck's depth too.
- The stages `update` and `repair` do not invoke `explore-pr`.
- `orchestrate-work` only decides whether there is a deck. Its landing brief
  carries no depth (`.claude/skills/orchestrate-work/reference/briefs.md:60-72`),
  so it needs no change.
- `land-pr` has tests for its scripts but none for its document. The item's
  `land-pr` criterion is met by reading; a small document test would hold it.

### How arguments reach the skill

`SKILL.md` has no `$ARGUMENTS`, so Claude Code appends the raw text after the
body as `ARGUMENTS: …`. The model does all the parsing. "Initial response"
(`:89-100`) distinguishes only a pull request number or URL from nothing;
anything else is focus by convention, and `argument-hint` (`:12`) names just
those two.

The `!` commands (`:41-56`, `:363`) run while the skill loads, before the model
sees an argument. They are `accelerator` reads, not `gh`, so "stops before any
`gh` command, workspace or subagent" can still be met.

The check has to come before "Initial response" acts, because that section
runs `gh pr view` when no pull request is given. `/explore-pr --depth vast`
must refuse rather than look for the branch's pull request.

Cases the item leaves open, which the plan can settle in a phrase:

- `--depth` given twice. Refusing is the simplest consistent rule.
- A workspace whose recorded depth is not one of the three. Treating it as no
  recorded depth lets the given one repair it.

### How other skills read and refuse flags

| Skill | Form | A bad value |
|---|---|---|
| `skills/design/inventory-design/SKILL.md:9`, `:128-132` | `--crawler code\|runtime\|hybrid`, one bullet per value | Not covered |
| the same, `:76-78` | `source-id` pattern | "report a clear error naming the offending characters and stop" |
| `skills/research/research-topic/SKILL.md:92-118` | `--depth N`, `--breadth N` | Clamps and warns; stops only on an empty value |
| `skills/decisions/create-adr/SKILL.md:63-66` | `--supersedes ADR-NNNN` | Error if no file, or several, match |
| `skills/work/sync-work-items/SKILL.md:97-98` | flags passed to the CLI | The CLI exits 2; "surface that and stop" |
| `skills/visualisation/visualise/SKILL.md:83-85` | subcommand passed to the CLI | Tell the user the valid subcommands |

So `--crawler` is the precedent for the form, and `source-id` for refusing in
prose before any work: name what was wrong, then stop. The `research-topic`
clamp is the pattern to avoid, since the item wants an error.

### An existing workspace

Step 1 sends an existing workspace to "Re-running" (`SKILL.md:108-109`). That
section (`:343-348`) sends the reader to `reference/re-running.md` only "if the
head moved"; "otherwise do only what is asked". Nothing there mentions depth:

- `reference/re-running.md:17-22` repeats step 4, whose commit commands depend
  on the depth, without saying to read it from `explore.json`.
- Step 4 opens by writing "the agreed depth" to `explore.json`, which could
  overwrite the recorded one on a re-run.

A rule kept only in `re-running.md` would be missed when the head has not
moved. The short rule belongs in `SKILL.md`; `re-running.md`, which has no line
limit, can add that step 4 follows the recorded depth and leaves it as it is.

A workspace with no recorded depth is a real case. Step 1 saves
`data/pr-description.md` (`:110`) well before step 4 writes `explore.json`, so
a run interrupted in between leaves one.

### The 363-line limit

`SKILL.md` has exactly 363 lines. `tests/test_documents.py:43-44` and `:356`
both assert `<= 363`; the second is inside the test for the definitions export,
so changing the limit means changing both. The limit has been raised twice:
from 350 to 360 when the depths were added (`daadf1509f`) and to 363 for the
`allowed-tools` lines (`15d3ebfa40`). Other changes made room instead, and the
item asks for that here.

Rewrapping gains nothing: refilling every paragraph at 80 columns saves no
lines. The table rows are single long lines, so words added to a row are free.

Estimated need, 13 to 15 lines:

| Rule | Where | Lines |
|---|---|---|
| Form, refusal, and precedence over free text and the recommendation | a short section before "Initial response" | about 10 |
| The recorded depth stands, or the given one is recorded | "Re-running" | 3 or 4 |
| Skip the depth question | `:157-158` already covers it | 0 or 1 |
| `argument-hint` and an example with `--depth` | `:12`, `:98-99` | 0 or 1 |

Where room can come from:

| Text | Lines | Judgement |
|---|---|---|
| "Reading notes back", `:328-341` | up to 8 of 14 | **Best.** Used only after a review, so a build never needs it. Move the reading order and follow-ups to a new `reference/` file, keeping the trigger, the data source and pointers. `reference/asking.md` must still be named in the section (`tests/test_documents.py:209-210`) |
| Opening, `:22-34` | about 4 of 13 | Safe. It restates the frontmatter description and "Two principles" |
| Build bullet, `:291-296` | 2 or 3 of 6 | Safe. `reference/content-model.md:454-460` sets out the exit code, warnings and notes; keep "never delete a citation or an anchor to silence one" |
| Report, `:350-361` | 2 or 3 of 12 | Possible, but it shapes every run's final message |
| Figure checks, `:303-308` | 0 | Leave. It is used in every build |

Keep the refusal itself in `SKILL.md`. If it sat in a reference file, the
skill would have to open that file before it could refuse.

Tests that constrain the edits, all in `tests/test_documents.py`:

- `:54-63`: step 3's table has exactly the rows `**Quick**`, `**Standard**` and
  `**Deep**`, and the step says "subagent".
- `:66-68`: steps 4 to 7 each mention "depth".
- `:13-26`: every bundled path a document names must exist.
- `:149-166`: the hosted-page rules in step 10 are read word for word.
- `:472-499`: script commands start with `python3`, no document uses `cd`, and
  `SKILL.md` keeps the working-directory rule.

### The pytest suite

`uv run pytest .claude/skills/explore-pr/tests` from the workspace root passed
936 tests in 34 seconds at this revision; `land-pr`'s 53 pass too. No
`mise run` lane runs either (`CLAUDE.md:150-160`). The suite reads documents and
runs scripts. It never runs the skill, so it can hold the wording but not the
behaviour.

`test_documents.py` is the place for the new tests, written first: the
`argument-hint` text, the refusal and its three values standing before step 1,
the recorded-depth rule in "Re-running", and the five eval cases. `:79-85`
already checks that eval ids are unique and that prompts and assertions are
not empty.

### The evals

`evals/evals.json` holds 14 cases, each with `id`, `prompt`,
`expected_output`, `files` (always empty) and `assertions` (a list of
`{"text": …}`). The next free ids are 15 to 19. Case 4 covers free-text quick
depth and case 2 covers being asked, so both also serve the "behaviour
unchanged" criterion.

**Nothing runs them.** No task or script reads the file apart from the document
tests, and the descriptions of pull requests #180 and #217 say the evals were
not run. The prompts are partly fictional: pull requests 412, 431, 432, 518
and 529 do not exist in this repository, and 233 and 310 are unrelated to what
cases 8 and 9 say. The new cases have to be run by hand, so they need real
pull requests.

A workable method, from precedents in the repository:

- Run `claude -p "/explore-pr …" --output-format stream-json --verbose` from
  the workspace root and judge the transcript: which commands ran, whether a
  subagent was spawned, what was asked.
- Answer the question set in a second turn with `--resume`, as
  `eval:ask-and-report` does (`tasks/README.md:2113-2143`). How the question
  tool behaves in a headless session was not tested here; try it first.
- Set the permission mode explicitly. In an earlier headless trial a pass's
  `Write` was refused (`evals/baselines/build-cost/pr-258-rebuild.json`,
  `designResumed`).
- Use a merged pull request, so its head cannot move during the work.
- Clear `.accelerator/tmp/explore-pr-<n>/` between cases, except the last one.
  The directory is ignored by version control.

| Case | Needs | Can stop | Cost |
|---|---|---|---|
| Given depth | A real pull request | Once `explore.json` is written | Reconnaissance only |
| Contradicts free text (`just a quick page --depth deep`) | The same one | The same point | Reconnaissance only |
| Unknown value | Nothing | Stops itself | One short turn |
| Missing value | Nothing | Stops itself | One short turn |
| Existing workspace, other depth | A workspace whose `explore.json` has `"depth": "quick"` and the real head | When it has named both depths | A few turns |

The last case is weak with an unmoved head: "spawns no subagents and exports no
commits" is then true whatever the skill does. Recording an earlier commit of
the pull request as `pr.head` makes the skill repeat step 4, which tests that
the commit commands are skipped at the recorded quick depth. Whether that
fixture also needs the older head's kept diff was not tested.

### What the runs cost

Recorded figures, at list prices, mostly from
`meta/research/codebase/2026-12-04-explore-pr-review-deck-effectiveness.md:120-146`:

- A full build with reading passes: median $167, range $93 to $596.
- The one quick build measured (#181): $14 to $23.
- Reconnaissance and briefing: 6% of the total, so about $10 at the median.
- Subagents: 77%, of which reading passes are 67% and design passes 9%.
- The later rebuild of #258 with bundles: $106 for its passes alone.
  Claude Code's own figures for those sessions add up to about a third of
  that, so treat every figure as an order of magnitude.

The five eval cases, stopped as above, should therefore cost far less than one
full build. The cost is in the third criterion: a standard and a deep run,
each followed until its last tests-and-records pass is launched. Those passes
start only when their reading passes finish, so such a run pays for nearly all
of its reading, roughly three quarters of a full build. At the median that is
about $125 a run and $250 for both. A small pull request should cost less, but
no small standard or deep build has been measured.

One small pull request can serve most criteria: under 800 added production
lines and no risky operation, which is what the fourth criterion needs. Very
small will not do. The skill sizes a pass at "roughly 2,000–3,000 lines"
(`SKILL.md:220`), yet deep must still give at least three passes and five
chapters, so the model may shrink the numbers for a tiny change. The wording
should say that a given depth's numbers hold whatever the size, and the chosen
pull request should have several distinct concepts.

### The skill script gate

`.claude/hooks/skill_script_gate.py`, registered in `.claude/settings.json`,
only ever allows a command or stays silent; it blocks nothing. This item
changes no script, so the gate needs no change and its tests need no run.

It does argue against adding a script to parse the arguments:

- The gate vouches for a script only when the command holds no shell syntax
  (`:10`, `:117-119`), including `?`, `#`, `*`, `~`, brackets and parentheses,
  even inside quotes. Focus text is free prose, so such a call would often fall
  back to the `allowed-tools` grant or a prompt.
- A new script would fall under the contributor rule in `CLAUDE.md:161-174`,
  and would run unprompted in every turn and subagent.
- The model would still have to pick the value out of the text first.

If one were added all the same, it would live in `scripts/`, run as
`python3 {skill dir}/scripts/<name>.py` by its absolute path, and take only the
depth word, never the focus.

## Differences from the item

Nothing contradicts a requirement or a criterion. Its line references are
correct. These details differ:

1. **Open Questions** says the user has been asked to confirm two defaults.
   Both are now decided, as the item assumed.
2. **The list of places depth acts** omits the recommendation
   (`SKILL.md:151-153`), the word cap, `streaming.md` and the reading pass's
   allowance. None needs an edit.
3. **`build.py` "reports" an unknown depth** as a warning only in a deck that
   uses passages, otherwise as a note.
4. **`--crawler` is a precedent for the form only.** Its skill does not say
   what to do with an unknown value.
5. **"New evals"** implies a way to run them. There is none, and the two
   descriptions found that mention running them say they were not run.

## Code References

- `.claude/skills/explore-pr/SKILL.md:12` - `argument-hint`
- `.claude/skills/explore-pr/SKILL.md:89-100` - Initial response
- `.claude/skills/explore-pr/SKILL.md:155-178` - the question set
- `.claude/skills/explore-pr/SKILL.md:328-348` - Reading notes back, Re-running
- `.claude/skills/explore-pr/reference/re-running.md:17-22` - repeats step 4
- `.claude/skills/explore-pr/tests/test_documents.py:43-85` - limit, depth and
  eval checks
- `.claude/skills/explore-pr/evals/evals.json` - cases 2, 4 and 7 cover depth
- `.claude/skills/land-pr/SKILL.md:106-118` - step L3
- `.claude/hooks/skill_script_gate.py:112-128` - which commands count as plain

## Architecture Insights

- The skill passes one settled value, "the agreed depth", from step 3 to later
  steps and then to `explore.json`. Keeping the argument at that single point
  avoids a second notion of depth.
- `SKILL.md` holds what every run needs, and `reference/` what some runs need.
  Refusal and the recorded-depth rule are the former; acting on a finished
  review is the latter.

## Historical Context

- `meta/plans/2026-12-05-decision-log-reviewable-by-construction.md:402` - an
  earlier change to `SKILL.md` planned as "net zero lines" under the limit
- `meta/reviews/work/PP-1087-non-interactive-depth-choice-for-explore-pr-review-1.md:299-300` -
  the review also found that full runs cost more than the size suggests
- `meta/prs/365-description.md:83-90` and `meta/prs/368-description.md:142-144` -
  how recent headless probes were run and recorded

## Related Research

- `meta/research/codebase/2026-12-04-explore-pr-review-deck-effectiveness.md`
- `meta/research/codebase/2026-12-29-PP-1098-where-the-skill-script-gate-and-its-tests-live.md`

## Open Questions

- **For the user, not blocking**: how much to spend on showing the standard and
  deep depths end to end. The default is one small pull request, run once at
  each depth to the stop the item allows.
- **For the plan**: which merged pull request to use. #233 (319 added lines, 12
  files, merged) is a candidate by size alone; its diff was not read, and it
  may be too small for deep.
