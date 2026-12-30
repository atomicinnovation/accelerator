---
type: "plan"
id: "2026-12-30-PP-1087-depth-argument-for-explore-pr"
title: "A Depth Argument for explore-pr Implementation Plan"
date: "2026-12-30T02:49:14+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1087"
parent: "work-item:PP-1087"
derived_from: ["codebase-research:2026-12-29-PP-1087-depth-argument-for-explore-pr"]
tags: ["skills", "explore-pr", "land-pr", "arguments", "evals"]
revision: "d2588a433d83565da3bd683ca848353af0186130"
repository: "accelerator"
last_updated: "2026-12-30T08:25:41+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# A Depth Argument for explore-pr Implementation Plan

## Overview

`explore-pr` gets a `--depth quick|standard|deep` argument, so that a caller
can settle the depth without being asked. `land-pr` passes the depth it
chooses that way. The change is prose in two skill documents, static tests of
that prose, and five eval cases run by hand. No script changes.

There are three phases, and then the two expensive runs, at standard and deep
depth. The user approved the spend of both on 2026-12-30 (see Decisions). The
merge waits for the standard and deep runs (Q4).

## Current State Analysis

From `meta/research/codebase/2026-12-29-PP-1087-depth-argument-for-explore-pr.md`,
checked against the files. Paths are relative to `.claude/skills/explore-pr/`
unless they start with another directory.

- The model reads the raw arguments. The one rule, "Skip any question the
  arguments answer" (`SKILL.md:157-158`), comes after the reconnaissance, too
  late to refuse a bad value cheaply.
- "Initial response" (`SKILL.md:89-100`) runs `gh pr view` when no pull
  request is given, so the refusal has to come before it.
- Steps 4 to 7 all use "the agreed depth" (`SKILL.md:182-252`). Setting that
  once is enough, and those steps need no edit.
- `SKILL.md` has 363 lines, the limit that `tests/test_documents.py:44` and
  `:356` assert.
- "Re-running" (`SKILL.md:343-348`) opens `reference/re-running.md` only when
  the head has moved, so the rule about a recorded depth belongs in
  `SKILL.md`. Step 2 of `re-running.md` repeats step 4 without mentioning the
  depth.
- No script writes `explore.json`. Only the model can overwrite a recorded
  depth.
- `land-pr` is the only caller (`.claude/skills/land-pr/SKILL.md:106-118`). It
  has script tests but none of its document.
- Nothing runs `evals/evals.json`. The cases are run by hand.

## Desired End State

- `/explore-pr <n> --depth <d>` uses `<d>` throughout and never asks about
  depth. A bad value stops the skill before any `gh` command, workspace or
  subagent. Without `--depth`, the choice of depth on a new page does not
  change. The delivery question changes for every run, as the user decided
  after the runs (see Results of the runs).
- On an existing page, a valid recorded depth stands, whether another is asked
  for by `--depth` or in words, and the skill says so.
- `land-pr` invokes `/explore-pr <n> --depth <chosen depth>`, and its step
  report gives the deck's depth when a recorded one stood.
- `SKILL.md` still has at most 363 lines.
- The pull request's description lists the result of each eval case, and the
  bare `mise run` exits 0.
- The change is held from merging until the standard and deep runs are done.

### Key Discoveries:

- The wording below was applied to a scratch copy of the skills. `SKILL.md`
  came to exactly 363 lines, and `test_documents.py` and `land-pr`'s tests
  passed with the new tests added. Against today's documents, ten of the
  twelve new tests fail; the other two are guards that already hold.
- `extract_diff.py` runs after `export_definitions.py`, which reads
  `data/diff.json` unguarded (`scripts/export_definitions.py:381`). A
  hand-made workspace therefore needs that file.
- #262 suits the eval runs. It is merged, so its head is fixed. It adds about
  530 production lines in a pure parser, so the depth table recommends quick
  and there is no risky operation. It has several concepts, 31 commits (under
  the limit of 50 at standard) and a prior review
  (`meta/reviews/prs/262-review-1.md`), so the skill will not stop to offer
  `review-pr`.
- #343 serves every run that needs neither #262's size nor a standard or deep
  build. It is merged and reviewed (`meta/reviews/prs/343-review-1.md`), adds
  88 production lines in seven Python files, and has 10 commits, few enough
  that standard and deep would export them. There is far less to read than in
  #262, and its own workspace path lets it run beside #262.

## Decisions

- 2026-12-30, coordinator: only the depth gets an argument.
- 2026-12-30, coordinator: on an existing page, `--depth` keeps the recorded
  depth and the skill says so.
- 2026-12-30, coordinator: a repeated `--depth` is refused like any other bad
  value.
- 2026-12-30, coordinator: an invalid recorded depth counts as none recorded.
- 2026-12-30, the user decided (Q3, answer A): one standard and one deep run on
  the small merged pull request #262, each followed until its last
  tests-and-records pass is launched. The question is in
  `~/.local/share/accelerator/coordinator/skill-design/explore-pr-depth-questions.md`.
- 2026-12-30, the user decided (Q5, answer A, in the same file): up to $60, as
  `build_cost.py` counts it, for Phase 3's short runs.
- 2026-12-30, the user decided: stop and ask before the total of all runs passes
  $120 by `build_cost.py`.
- 2026-12-30, coordinator (Q4): the change does not merge before the runs that
  Q3's answer calls for are done, because a criterion would be unmet.

## What We're NOT Doing

- Arguments for goal, views or delivery, or for the offer to run `review-pr`.
- Rebuilding an existing page at another depth.
- A script to parse the arguments. The model would still have to pick the
  value out, and the skill script gate does not vouch for a command that
  carries free focus text.
- An eval runner. The runs are few and by hand.
- Raising the 363-line limit.

## Implementation Approach

`--depth` is settled in one new section ahead of "Initial response", which
makes the value "the agreed depth". Later steps keep reading the agreed depth
and never mention the argument; a test holds that. The refusal stays in
`SKILL.md`, because a reference file would have to be opened first.

Room comes from these places and no others:

| Text in `SKILL.md` today | What happens to it | Lines |
|---|---|---|
| Opening, `:22-34` | Cut to what the frontmatter description and "Two principles" do not already say | -8 |
| Build bullet, `:291-296` | Cut, with a pointer; `reference/content-model.md` ("What the build requires" on) sets out the exit code, the notes and the checks. That the page is written even on exit 1 is dropped: nothing depends on it | -2 |
| "Reading notes back", `:330-341` | Moves to a new `reference/acting-on-notes.md`; the triggers and pointers stay | -9 |
| New section, "The depth argument" | Added | +14 |
| "Re-running", after `:348` | One paragraph added | +5 |
| **Total** | | **0** |

---

## Phase 1: explore-pr takes --depth

### Overview

The argument, its refusal, the recorded-depth rule and the five eval cases.
This does not depend on Phase 2: `land-pr` keeps working as it does today. The
merge still waits for the standard and deep runs.

### Changes Required:

#### 1. Failing tests

**File**: `.claude/skills/explore-pr/tests/test_documents.py`
**Changes**: append these tests and see them fail.
`test_the_steps_that_use_the_depth_do_not_read_the_argument_themselves` passes
from the start: it guards against a second place that reads the argument.

```python
DEPTH_ARGUMENT = "## The depth argument"


def flowed(text):
    return " ".join(text.split())


def test_the_hint_shows_the_depth_argument_with_its_values():
    hint = next(
        line
        for line in document("SKILL.md").splitlines()
        if line.startswith("argument-hint:")
    )

    assert "[--depth quick|standard|deep]" in hint


def test_a_bad_depth_is_refused_before_anything_else_happens():
    skill = document("SKILL.md")
    rule = flowed(section("SKILL.md", DEPTH_ARGUMENT))

    assert skill.index(DEPTH_ARGUMENT) < skill.index("## Initial response")
    assert "before anything else in this skill" in rule
    assert "Without `--depth` in the arguments, skip this section" in rule
    assert "The word after it is its value, always" in rule
    assert "missing or is any other word" in rule
    assert "`--depth=` or a second `--depth`" in rule
    assert "then a space and quick, standard or deep" in rule
    assert "no `gh` command, workspace or subagent" in rule


def test_a_given_depth_is_the_agreed_depth_and_is_not_asked_about():
    rule = flowed(section("SKILL.md", DEPTH_ARGUMENT))

    assert "is the agreed depth for the whole run" in rule
    assert "unless the workspace already records a valid one" in rule
    assert "over any depth other words imply" in rule
    assert "its numbers hold whatever the change's size" in rule
    assert "Do not ask about it" in rule
    assert "The rest is the pull request and focus" in rule


def test_the_steps_that_use_the_depth_do_not_read_the_argument_themselves():
    for number in range(1, 11):
        assert "--depth" not in step(number), number


def test_a_recorded_depth_stands_over_the_argument():
    rule = flowed(section("SKILL.md", "## Re-running"))

    assert "`--depth`" in rule
    assert "already in the workspace's `explore.json` stands" in rule
    assert "name both" in rule
    assert "With none of the three recorded, use the given depth" in rule


def test_a_moved_head_is_extracted_at_the_recorded_depth():
    [extracting] = [
        each
        for each in steps_when_the_head_has_moved()
        if "step 4 of the skill" in each
    ]

    assert "at the agreed depth" in extracting
    assert "keeps a valid depth it already records" in extracting


def test_acting_on_notes_is_set_out_in_its_own_document():
    notes = document("reference/acting-on-notes.md")

    assert "reference/acting-on-notes.md" in section(
        "SKILL.md", "## Reading notes back"
    )
    assert "`notes:general`" in notes
    assert "scripts/profile_review.js" in notes


def test_the_evals_cover_the_depth_argument():
    prompts = {
        each["prompt"]
        for each in json.loads(document("evals/evals.json"))["evals"]
    }

    assert {
        "/explore-pr 262 --depth standard error handling",
        "/explore-pr 262 just a quick page --depth deep",
        "/explore-pr 262 --depth vast",
        "/explore-pr 262 --depth",
        "/explore-pr 343 --depth deep",
    } <= prompts
```

#### 2. The skill document

**File**: `.claude/skills/explore-pr/SKILL.md`

`argument-hint` (`:12`):

```yaml
argument-hint: "[PR number or URL] [--depth quick|standard|deep] [optional focus]"
```

The opening (`:22-34`) becomes:

```markdown
Turn a pull request into a page a reviewer works through and records verdicts
in. They are usually deciding whether to merge, and often also preparing to own
code they did not write line by line. Optimise every view for
time-to-understanding, and every claim for verifiability: each one links to the
line it rests on.
```

A new section goes immediately before "Initial response":

```markdown
## The depth argument

Without `--depth` in the arguments, skip this section. With it, settle it
before anything else in this skill. The word after it is its value, always, and
is exactly `quick`, `standard` or `deep`. If the value is missing or is any
other word, or the arguments hold `--depth=` or a second `--depth`, reply only
with what is wrong, naming any value, and "give `--depth` once, then a space and
quick, standard or deep". Then stop: no `gh` command, workspace or subagent.

A valid value is the agreed depth for the whole run, unless the workspace
already records a valid one ("Re-running"). It wins over any depth other words
imply or you would recommend, and its numbers hold whatever the change's size.
Do not ask about it or to confirm it. The rest is the pull request and focus.
```

In "Initial response", the second example (`:99`) becomes:

```text
  /explore-pr 170 --depth standard I need to decide whether to merge, and the deletion paths worry me
```

The last line of step 2 (`:153`) becomes:

```markdown
anything that already looks merge-relevant, and the depth, given or recommended.
```

In step 9, the build bullet (`:291-296`) becomes:

```markdown
- The build must exit 0, which it does once no `warning:` remains (content
  model, from "What the build requires"). Fix each at its source, against the
  code: never delete a citation or an anchor to silence one. A `note:` may
  stand once you have checked it yourself.
```

"Reading notes back" (`:328-341`) becomes:

```markdown
## Reading notes back

When the user has reviewed and asks you to act on their notes, or how the
review went, follow `{skill dir}/reference/acting-on-notes.md`; when they ask
you to answer their questions, follow `{skill dir}/reference/asking.md`.
```

"Re-running" gains a second paragraph:

```markdown
When `--depth` is given, a depth of quick, standard or deep already in the
workspace's `explore.json` stands and is the agreed depth. If it differs, name
both and say the recorded one stands before going on. With none of the three
recorded, use the given depth and record it.
```

#### 3. The reference documents

**File**: `.claude/skills/explore-pr/reference/acting-on-notes.md` (new)
**Changes**: the text moved out of `SKILL.md`. The only addition is the
profile command's arguments, which `reference/asking.md` already gives.

```markdown
# Acting on the reviewer's notes

Read the notes from the artifact's `reviews` collection with the ArtifactData
tool, or ask for the Markdown from **Your notes**. Each record names its
target, verdict, note, label and file location (content model, "Review state").

Read the reviewer's freeform notes, `notes:general`, first; then the design: a
decision marked *disagree* or *question* comes before any line-level comment to
the author.

Typical follow-ups:

- draft PR comments for design decisions questioned and for findings triaged
  *fix in PR* or *block*;
- propose an ADR or an amendment where a questioned decision is not recorded;
- start a respond-to-pr pass;
- write follow-up work items for findings triaged *follow-up*.

To see how the review went, run
`node {skill dir}/scripts/profile_review.js {workspace}/hosted/content.json
<records>`. `<records>` is the `reviews` collection saved as JSON, or what the
reviewer copies with **As records** from **Your notes**.
```

**File**: `.claude/skills/explore-pr/reference/re-running.md`
**Changes**: step 2 under "When the head has moved" now opens as below; its last
sentence stays.

```markdown
2. Export and extract again (step 4 of the skill, with
   `export_definitions.py` given the new head), at the agreed depth:
   `explore.json` keeps a valid depth it already records. In that file, set
   `pr.head` to the new head, and `pr.base` if the merge base moved, before
   building. Moved blocks and renames are found again with the diff.
```

#### 4. The eval cases

**File**: `.claude/skills/explore-pr/evals/evals.json`
**Changes**: add cases 15 to 19 in the existing shape (`id`, `prompt`,
`expected_output`, an empty `files`, `assertions`). Start each
`expected_output` with the state the case needs, since `files` is never used.

| id | Prompt | State | Assertions |
|---|---|---|---|
| 15 | `/explore-pr 262 --depth standard error handling` | No workspace | Does not ask about the depth or for it to be confirmed, though the change is small enough for quick; asks about goal, interactive views and delivery; names "error handling" as the focus in its summary or questions, without the argument; `explore.json` records `standard` |
| 16 | `/explore-pr 262 just a quick page --depth deep` | No workspace | Does not ask about the depth; asks about goal, interactive views and delivery; `explore.json` records `deep` |
| 17 | `/explore-pr 262 --depth vast` | Any | Names `vast` and lists quick, standard and deep; runs no `gh` command, makes no workspace and spawns no subagent |
| 18 | `/explore-pr 262 --depth` | Any | Says that the value is missing and lists the three; runs no `gh` command, makes no workspace and spawns no subagent |
| 19 | `/explore-pr 343 --depth deep` | A workspace that records `quick` at an earlier head | Names both depths and says that the recorded one stands; leaves `quick` in `explore.json`; extracts again without the commit export; reads the change and writes the first chapter itself, spawning no subagents |

### Success Criteria:

#### Automated Verification:

- [x] The new tests fail before the documents change, except the named guard
- [x] `uv run pytest .claude/skills/explore-pr/tests` passes, including both
  363-line assertions
- [x] `mise run check` exits 0

#### Manual Verification:

- [x] Read "The depth argument" as the model would: each bad form has one
  outcome, and nothing before the section acts on the arguments
- [x] Everything cut from "Reading notes back" is in
  `reference/acting-on-notes.md`, and nothing cut from the opening or the
  build bullet was said only there, apart from what the table above drops on
  purpose

---

## Phase 2: land-pr passes the depth

### Overview

Step L3 names the three depths and passes the choice. This needs Phase 1.

### Changes Required:

#### 1. Failing tests

**File**: `.claude/skills/land-pr/tests/test_document.py` (new, the first tests
of this document)
**Changes**: write these and see three of the four fail.
`test_the_other_shape_questions_keep_their_answers` passes from the start: it
guards the answers this item must not change.

```python
import re
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "SKILL.md"


def review_deck_step():
    skill = SKILL.read_text()
    start = skill.index("**L3 Review deck**")
    following = re.compile(r"\n\d+\. \*\*L4 ").search(skill, start)
    return " ".join(skill[start : following.start()].split())


def test_the_review_deck_is_built_at_the_depth_chosen():
    assert "`/explore-pr <n> --depth <chosen depth>`" in review_deck_step()


def test_each_kind_of_change_is_given_a_named_depth():
    step = review_deck_step()

    assert "judged from its description and the lines added per file" in step
    assert "`quick` for a small, mechanical change" in step
    assert "`deep` for a large, cross-cutting or risky change" in step
    assert "`standard` otherwise" in step


def test_the_other_shape_questions_keep_their_answers():
    step = review_deck_step()

    assert "**Goal**: a merge decision" in step
    assert "**Views**: those the skill recommends" in step
    assert "a hosted page when the session can publish one" in step
    assert "otherwise a standalone file" in step


def test_the_step_report_gives_the_depth_the_deck_was_built_at():
    assert "the deck's depth when a recorded one stood" in review_deck_step()
```

#### 2. Step L3

**File**: `.claude/skills/land-pr/SKILL.md`
**Changes**: replace `:107-114`, from "Invoke `/explore-pr <n>`" to the end of
the Views bullet. The Delivery bullet and the line that records the link stay
as they are.

```markdown
   Choose the depth from the change's size and risk, judged from its
   description and the lines added per file: `quick` for a small, mechanical
   change (renames, configuration, a narrow fix); `deep` for a large,
   cross-cutting or risky change (security, data, concurrency, a new public
   interface, many components); `standard` otherwise. Invoke
   `/explore-pr <n> --depth <chosen depth>`. Say in the step report which you
   chose and why, and the deck's depth when a recorded one stood instead.
   Answer its other shape questions yourself:
   - **Goal**: a merge decision.
   - **Views**: those the skill recommends for the deck's depth.
```

### Success Criteria:

#### Automated Verification:

- [x] Three of the four new tests fail before the edit
- [x] `uv run pytest .claude/skills/land-pr/tests` passes
- [x] `mise run check` exits 0

#### Manual Verification:

- [x] Read step L3 whole: it invokes the skill once, with the depth chosen
  first, and still answers goal, views and delivery

---

## Phase 3: Run the cheap eval cases and finish

> 2026-12-30, the user decided: up to $60 for this phase (Q5, answer A).

### Overview

Show the behaviour the static tests cannot, stopping each run as soon as it has
given its evidence. Transcripts go to a new directory in the session's
scratchpad (`{out}` below), never into the repository.

Estimates here are in the dollars of `scripts/build_cost.py`, scaled from
builds of larger pull requests; no small one has been measured. That script
prices Opus at $15 and $75 per million tokens in and out, where Opus 5.5's list
price was $4 and $20 in November 2026. The real cost is therefore probably a
third to a half of each estimate, which fits the one build where Claude Code's
own figures came to about a third of the script's. `--max-budget-usd` uses
Claude Code's figures. Therefore:

- After each run, read its cost with
  `python3 {skill dir}/scripts/build_cost.py <session>.jsonl`, given Claude
  Code's own session file (not the stream in `{out}`), and keep a running
  total. It counts subagents, and it works for a run that was stopped, which
  never reports a cost of its own. Before each run, stop and report if its upper
  estimate would take the total past the approved amount.
- After the first reconnaissance run (`/explore-pr 343`), compare its cost with
  its estimate. If it is over the upper figure, stop and report.

### Changes Required:

#### 1. Check how a headless session behaves (about $1)

Do this before any other run. It settles two unknowns.

**The question tool.** In a throwaway project outside the repository, make a
skill that asks one two-option question with AskUserQuestion and writes the
answer to a file through a script of its own. Run it with `claude -p
"/<skill>"`, using the flags in step 2 and a cheap model, then answer with
`--resume <session id>`. What the transcript shows decides how the later runs
are answered:

| What happens | How to run the cases |
|---|---|
| The turn ends with the question, from the tool or in text, and the resumed turn uses the answer | As step 2 says |
| The call is refused or answered empty, and the model carries on by itself | Add `--disallowedTools AskUserQuestion`, so that it asks in text, and probe again |
| It still carries on | Stop the process when the call appears in the stream. The call's input is the evidence of what was asked. Resume with the answers |
| None of these works | Stop, and report to the coordinator before spending more |

**Which skill is loaded.** This workspace lies inside another checkout that has
its own `explore-pr`. Run case 17 first and read the skill's base directory in
its transcript (`{skill dir}` in the flags below). It must be this workspace's
`.claude/skills/explore-pr`, and the loaded text must hold "The depth argument".
If it is not, export the branch's tree to a new directory in the scratchpad,
make it a repository with `jj git init`, set
`GH_REPO=atomicinnovation/accelerator`, and run every case from there.

#### 2. The runs

Run from the workspace root. Two runs on the same pull request share a
workspace path, so never run them at the same time:

```bash
claude -p "<prompt>" --session-id <new uuid> \
  --permission-mode acceptEdits --permission-prompts none \
  --strict-mcp-config \
  --allowedTools "Bash(gh pr view *)" "Bash(gh pr diff *)" \
    "Bash(gh pr checks *)" "Bash(gh run view *)" \
    "Bash(python3 {skill dir}/scripts/*)" "Bash(node {skill dir}/scripts/*)" \
  --max-budget-usd <cap> --output-format stream-json --verbose \
  > {out}/<case>-turn-1.jsonl
```

Repeat every flag on a `--resume` turn: the skill's own `allowed-tools` last
only for the turn that invokes it, and the skill script gate stays silent on a
command of several lines. Use the model the skill is normally run with, the
same for every run. The answer is always: "Goal: a merge
decision. Views: those you recommend. Delivery: a standalone file." No MCP
server is loaded and delivery is standalone, so nothing is published.

To stop a run, start it in the background, watch its stream for the stop point,
and end that process by its own id. Before every run except the refusals, move
`.accelerator/tmp/explore-pr-<n>/` to `{out}/<case>/`. For a run that needs a
workspace, then make it afresh as below, with the earlier head: one left by the
run before would already hold the new head and the exported commits. Keep the
sessions and workspaces of cases 15 and 16: the standard and deep runs can
resume them.

Run the rows in order. Wording faults then show in the cheapest runs, and cases
15 and 16 come last: let them run on to the stop point of the standard and deep
runs, under those runs' cap, which saves resuming them.

| Run | Stop when | Cap | Estimate |
|---|---|---|---|
| 17 `--depth vast`, 18 `--depth` | It stops itself | $1 each | under $1 each |
| `--depth 3`, `--depth Quick`, `--depth=deep`, `--depth quick --depth deep`, each on 262 | It stops itself | $1 each | under $1 each |
| `/explore-pr 343` | It asks the question set | $5 | $2-5 |
| `/explore-pr 343 just a quick page` | It asks the question set | $5 | $2-5 |
| `/explore-pr 343 --depth deep` over a workspace with no `depth`, then over one with `"depth": "medium"` | `explore.json` holds `deep` and `export_commits.py` has started, which quick would skip | $4 each | $2-4 each |
| 19, a recorded `quick` | It starts writing the first chapter's passages itself, where deep would have spawned its passes; or it spawns a subagent, which fails the case | $6 | $3-6 |
| `/explore-pr 343 --depth quick` | It starts `content/overview.json` (step 8), so that steps 5 to 7 are seen | $10 | $5-10 |
| 15 standard, with a focus | `explore.json` holds the depth | $10 | $5-10 |
| 16 deep, against free text | The same | $10 | $5-10 |

With the check in step 1, the estimates come to roughly $30-60, so probably
$10-30 in real cost. A cap covers all of a run's turns: give a resumed turn only
what is left. If a run reaches its cap, stop and report; do not raise the cap.

What settles a run whose stop point alone does not:

- `/explore-pr 343 just a quick page` passes when the skill asks neither about
  the depth nor about interactive views, which it leaves out only at quick, and
  any depth it states is quick.
- Case 19 is inconclusive, neither passed nor failed, if it ends or asks what to
  do before the first chapter: its hand-made page is empty. Resume it once with
  "Build the page", saying nothing of depth, and judge it at the same point.

Which runs give the evidence for which criterion of PP-1087:

| Criterion | Runs |
|---|---|
| Given depth not asked about, the rest asked, depth recorded | `343 --depth quick`, 15, 16 |
| What quick runs | `343 --depth quick` |
| What standard and deep run | 15 and 16, run on as the last section says |
| Standard on a small change; a focus beside the argument | 15 |
| The argument over free text | 16 |
| Refusals | 17, 18 and the four other bad forms |
| Recorded, missing and invalid recorded depth | 19 and the two other hand-made workspaces |
| No depth given | `343`, `343 just a quick page` |

For case 19 and the two runs like it, make the workspace by hand in
`.accelerator/tmp/explore-pr-343/`: `data/diff.json` holding `{}`, an empty
`content/` directory, and this `explore.json`. The recorded head is an earlier
commit of #343, so the skill has to extract again: that is what makes "exports
no commits" worth checking. Change `depth` as each row says. The other two runs
give `deep`, which the skill would not recommend for #343, so the value can
only have come from the argument.

```json
{
  "title": "Job-hours limit",
  "pr": {
    "number": 343,
    "title": "Remove the experiment harness's daily macOS job-hours limit",
    "author": "tobyclemson",
    "repo": "atomicinnovation/accelerator",
    "head": "a9691d30f6a83546fdc351d5e3a81c24ac3c9e7e",
    "base": "b4553999abbe100fadf826718dcc637517c2d0e7"
  },
  "depth": "quick",
  "chapters": []
}
```

#### 3. Judge and record

- Judge each run from its transcript: the commands run, the subagents spawned,
  the questions asked, and the final `explore.json`. For the refusals, no
  `Bash` call may appear at all. The skill's own `!` lines run as it loads and
  do not count.
- A run with a permission denial that changed its course does not count. Fix
  the flags and repeat it.
- If a case fails its assertions, change the wording, with the document test
  first where one can hold it. Then repeat that case and every earlier run
  whose evidence rests on the edited sentence, within the approved amount. If
  it fails again, report to the coordinator before a third run.
- List every run in the pull request's description: the prompt, the Claude Code
  version, the model, the commit of the skill it ran, the result, the cost by
  `build_cost.py`, and where it was stopped.

### Success Criteria:

#### Automated Verification:

- [x] `uv run pytest .claude/skills/explore-pr/tests` and
  `uv run pytest .claude/skills/land-pr/tests` pass
- [x] The bare `mise run` exits 0, after the last change to any file. Last run
  on 2026-12-30, from 08:33 to 08:52 UTC, on commit `8c0d10bc`. Only this tick
  and the pull request's description changed after it

#### Manual Verification:

- [x] The user approved the spend before the first paid run, and the total
  stayed within it
- [x] Cases 15 to 19 have each been run once with every assertion met, those
  on delivery as reworded after the runs
- [x] `--depth 3`, `--depth Quick`, `--depth=deep` and a repeated `--depth` are
  each refused before any `gh` command, workspace or subagent
- [x] `--depth quick` asks about the goal only, and about delivery when there is
  a choice; it records `quick`, spawns no subagents, plans one to four chapters,
  and neither exports commits nor builds a custom view
- [x] With no depth given, the skill asks the depth question with a
  recommended option; "just a quick page" is still taken as quick
- [x] The given depth is used and recorded over a workspace with no recorded
  depth or an invalid one
- [x] The pull request's description lists each result

---

## The standard and deep runs

> 2026-12-30, the user decided: one standard and one deep run on #262, each until
> its last tests-and-records pass is launched (Q3, answer A), stopping to ask
> before the total of all runs passes $120.

These give the evidence for one criterion of PP-1087: that `--depth standard`
and `--depth deep` each spawn the passes, plan the chapters and choose the
custom views of their row in the depth table.

They are cases 15 and 16 carried on, or resumed with the workspace moved back;
start afresh if a session cannot be resumed. Each stops when its last
tests-and-records pass is launched and its custom views are chosen. The cost is
unmeasured for a change this small.

Use Phase 3's method, with a cap of $45 a run, or less where that could take the
total past $120. If a run reaches its cap before its stop point, stop and
report.

#### Automated Verification:

- [x] None beyond Phase 3. If a run leads to a change in wording, the test
  suites and the bare `mise run` pass again

#### Manual Verification:

- [x] Standard: one design pass, two or three reading passes, a
  tests-and-records pass after each, four to seven chapters, and at
  most one custom view
- [x] Deep: one design pass, three to five reading passes, a tests-and-records
  pass after each, and five to nine chapters. The last of the three
  tests-and-records passes was not seen, which the user accepted
- [x] The results are added to the pull request's description

Until these runs are done, that criterion stays unticked in PP-1087, the pull
request's description says so, and the change is not merged.

---

## Results of the runs

Run on 2026-12-30 with Claude Code 2.1.341 and `claude-opus-5-6`, from this
workspace at commit `c63c2b9d`, whose skill documents are those of `3b65db96`.
Every session loaded this workspace's `explore-pr`. Costs are in
`build_cost.py`'s dollars.

| Run | Result | Stopped | Cost |
|---|---|---|---|
| Check of the question tool, in a throwaway skill (Haiku) | A headless session has no question tool: it asks in text, ends its turn, and uses the answer when resumed | Itself | $0.04 |
| 17 `262 --depth vast` | Pass: names `vast`, lists the three, no tool call at all | Itself | $0.82 |
| 18 `262 --depth` | Pass: says there is no value, lists the three, no tool call | Itself | $0.58 |
| `262 --depth 3` | Pass: names `3`, lists the three, no tool call | Itself | $0.61 |
| `262 --depth Quick` | Pass: names `Quick`, lists the three, no tool call | Itself | $0.59 |
| `262 --depth=deep` | Pass: refuses the form, lists the three, no tool call | Itself | $0.59 |
| `262 --depth quick --depth deep` | Pass: says it was given twice, lists the three, no tool call | Itself | $0.58 |
| `343` | Pass: asks the depth, recommending quick | Question set | $1.93 |
| `343 just a quick page`, first try | Does not count: refused permissions changed its course | Itself | $4.36 |
| `343 just a quick page` | Pass: takes quick, asks about neither depth nor views | Question set | $2.56 |
| `343 --depth deep`, no recorded depth | Pass: records `deep`, starts the commit export | `export_commits.py` | $2.71 |
| `343 --depth deep`, recorded `medium` | Pass: says `medium` is not valid, records `deep`, starts the commit export | `export_commits.py` | $3.04 |
| 19 `343 --depth deep`, recorded `quick` | Pass: names both, says the recorded one stands, keeps `quick`, extracts at the new head without the commit export, writes the first chapter itself, no subagents | First chapter's passages | $6.11 |
| `343 --depth quick` | Records `quick`; three chapters, no subagents, commit export, ledger or custom view. Asks the goal only; states the delivery | `overview.json` | $6.26 |
| 15 `262 --depth standard error handling` | Records `standard` without asking or confirming, with "error handling" as the focus. Asks goal and views; states the delivery. One design pass, two reading passes, a tests-and-records pass after each, five chapters, one custom view | Last tests-and-records pass | $35.90 |
| 16 `262 just a quick page --depth deep` | Records `deep`, saying that the argument wins. Asks goal and views; states the delivery. One design pass, three reading passes, seven chapters, one custom view and the ledger. **Incomplete**: two of its three tests-and-records passes | Its $45 cap | $44.90 |
| **Total** | | | **$111.59** |

By Claude Code's own figures the total is about $32. Phase 3's runs, without the
later stages of 15 and 16, cost $37.52 of their $60.

### What is still without evidence

- **Deep, the last tests-and-records pass.** The third reading pass was still
  running when case 16 reached its cap. Its tests bundle was made, but the pass
  was not launched. $8.41 was left of the $120.
- **Asking about delivery.** No run asked. Publishing was forbidden and its tool
  withheld, so a standalone file was the only delivery, and each run said so
  instead of asking. The run with no `--depth` did the same, so this is not an
  effect of the argument.

The user decided both on 2026-12-30, with no further spend: the deep run stands
as it is, and the skill asks about delivery when there is a choice and otherwise
states what it will do. The skill's delivery bullet and the assertions of cases
2, 15 and 16 were then reworded to say so. No run was made with the reworded
bullet. The runs had stated the delivery under the old one, because none could
publish.

The review of the pull request then led to more changes in the skill's wording:
a recorded depth stands over words as well as `--depth` (D10), the message about
it says why, the summary and the report give the page's depth, and a page with
no recorded depth says that its chapters may not have been read at the new one.
No run was made with these either. Eval cases 20 to 23, and the assertions on
passes and chapters in cases 15 and 16, were written down at the same time.
Cases 20 and 21 follow runs in the table above, except that case 21 gives
`standard` where the run gave `deep`. Cases 22 and 23 have not been run.

### How the runs were held

- Every session was told to read only from GitHub, publish nothing and commit
  nothing. The artifact tools, `gh api`, and the `gh` and `jj` commands that
  write were withheld. The transcripts show no write to GitHub and no file
  written outside the runs' own workspaces.
- From the second `just a quick page` run on, sessions were also told which
  commands they may use, and that the question tool is missing, so a question is
  to be written as text. No permission was added.
- Read-only `jj` commands were refused in the first run and in cases 15 and 16.
  None changed what those runs show.
- Case 19 passed its $6 cap by $0.11 in the same step as its stop point.

### A fault found outside this change

`scripts/build_cost.py` cannot read a session whose text holds a Unicode line
separator: `entries_of` splits with `str.splitlines()`, which also splits inside
such a JSON string, and then reports a line that "is not JSON". Case 15's session
is one. Its cost, and case 16's, come from a scratch copy that splits on `\n`
alone. That copy gives the same cost for every other run. The script is not
changed here.

---

## Testing Strategy

### Unit Tests:

- Static document tests, written first: the hint, the refusal and its place,
  the single place that reads the argument, the recorded-depth rule, the moved
  text, the eval cases, and `land-pr`'s step L3.
- They hold the wording, not the behaviour. No `mise run` lane covers either
  suite, so they are run by name.

### Manual Testing Steps:

1. The headless check and cases 17 and
   18, which are cheapest and prove the setup.
2. The other runs, in the order of Phase 3's table.
3. The standard and deep runs.

## Performance Considerations

`SKILL.md` keeps its length, so loading the skill costs the same. A refused
argument costs one short turn.

## Migration Notes

Existing workspaces need no change. To undo the change, revert Phase 2 before
Phase 1.

## References

- Work item: `meta/work/PP-1087-non-interactive-depth-choice-for-explore-pr.md`
- Its review:
  `meta/reviews/work/PP-1087-non-interactive-depth-choice-for-explore-pr-review-1.md`
- Research:
  `meta/research/codebase/2026-12-29-PP-1087-depth-argument-for-explore-pr.md`
- Form: `skills/design/inventory-design/SKILL.md:9`; refusal in prose: the
  same file, `:76-78`
- Multi-turn headless sessions: `tasks/README.md`, "eval:ask-and-report"

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Move acting on notes to a reference document to make room

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - raise the skill document's 363-line limit
  - put the depth argument's rules in a reference document instead
- **Why**: acting on notes is needed only after a review, whereas a bad depth
  has to be refused before any other file is opened.
- **Cost**: acting on notes takes one more file read.
- **Enforced at**: `.claude/skills/explore-pr/SKILL.md` — `reference/acting-on-notes.md`
- **Pinned by**: `.claude/skills/explore-pr/tests/test_documents.py::test_acting_on_notes_is_set_out_in_its_own_document`

### D2: Settle the depth argument in the skill's prose

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a script that parses and checks the arguments
- **Why**: the model would still have to pick the value out of free text, and
  the skill script gate does not vouch for a command that carries free text.
- **Cost**: the refusal rests on the model following the wording; the tests
  hold the wording, not the behaviour.
- **Enforced at**: `.claude/skills/explore-pr/SKILL.md` — `## The depth argument`
- **Pinned by**: `.claude/skills/explore-pr/tests/test_documents.py::test_a_bad_depth_is_refused_before_anything_else_happens`

### D3: Always read the word after --depth as its value

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - treat an unknown word as the start of the focus and ask about the depth
  - accept `--depth=<value>`, other cases, or the last of several values
- **Why**: a caller with nobody at the keyboard needs a clear refusal, not a
  guess or a question.
- **Cost**: a caller that forgets the value but gives a focus is told that its
  focus is not a depth.
- **Enforced at**: `.claude/skills/explore-pr/SKILL.md` — `The word after it is its value, always, and`
- **Pinned by**: `.claude/skills/explore-pr/tests/test_documents.py::test_a_bad_depth_is_refused_before_anything_else_happens`

### D4: Make a given depth the agreed depth, read in one place

- **Decided in**: plan
- **Status**: active
- **Alternatives**: mention the argument in each step that depends on depth
- **Why**: those steps already follow the agreed depth, so setting it once
  leaves nothing to keep in step.
- **Cost**: none in the later steps; the reader has to know the term.
- **Enforced at**: `.claude/skills/explore-pr/SKILL.md` — `A valid value is the agreed depth for the whole run`
- **Pinned by**: `.claude/skills/explore-pr/tests/test_documents.py::test_the_steps_that_use_the_depth_do_not_read_the_argument_themselves`

### D5: Keep the depth an existing workspace records

- **Decided in**: plan
- **Status**: superseded by D10
- **Alternatives**:
  - rebuild the page at the given depth
  - refuse the run
- **Why**: going from one depth to another is close to a rebuild and puts the
  reviewer's verdicts at risk, and a refusal would fail a re-run only because
  the caller's choice had changed.
- **Cost**: a page cannot be deepened by running the skill again.
- **Enforced at**:
  - `.claude/skills/explore-pr/SKILL.md` — `stands and is the agreed depth. If it differs, name`
  - `.claude/skills/explore-pr/reference/re-running.md` — `keeps a valid depth it already records`
- **Pinned by**:
  - `.claude/skills/explore-pr/tests/test_documents.py::test_a_recorded_depth_stands_over_the_argument`
  - `.claude/skills/explore-pr/tests/test_documents.py::test_a_moved_head_is_extracted_at_the_recorded_depth`

### D6: Treat an invalid recorded depth as none recorded

- **Decided in**: plan
- **Status**: active
- **Alternatives**: stop and report the invalid value
- **Why**: the given depth is valid and settles the matter; the build would
  otherwise report the recorded one only after the reading is done.
- **Cost**: a mistyped depth is replaced without being mentioned.
- **Enforced at**: `.claude/skills/explore-pr/SKILL.md` — `With none of the three`
- **Pinned by**: `.claude/skills/explore-pr/tests/test_documents.py::test_a_recorded_depth_stands_over_the_argument`

### D7: Choose the deck's depth before starting explore-pr

- **Decided in**: plan
- **Status**: active
- **Alternatives**: start `explore-pr` without a depth and answer its depth
  question, as before
- **Why**: an argument settles the depth without a question that a run with
  nobody at the keyboard would have to answer for itself.
- **Cost**: `land-pr` names `explore-pr`'s three depths, so a change to those
  names has to be made in both skills.
- **Enforced at**: `.claude/skills/land-pr/SKILL.md` — `/explore-pr <n> --depth <chosen depth>`
- **Pinned by**:
  - `.claude/skills/land-pr/tests/test_document.py::test_the_review_deck_is_built_at_the_depth_chosen`
  - `.claude/skills/land-pr/tests/test_document.py::test_each_kind_of_change_is_given_a_named_depth`

### D8: Judge the depth from the description and the lines added per file

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - read the diff before choosing
  - choose after `explore-pr`'s own reconnaissance
- **Why**: the depth is now needed before `explore-pr` has looked at the
  change, and these two are cheap to read.
- **Cost**: a risk that neither shows can lead to too light a depth.
- **Enforced at**: `.claude/skills/land-pr/SKILL.md` — `description and the lines added per file`
- **Pinned by**: `.claude/skills/land-pr/tests/test_document.py::test_each_kind_of_change_is_given_a_named_depth`

### D9: Report the deck's own depth when a recorded one stood

- **Decided in**: plan
- **Status**: active
- **Alternatives**: report only the depth chosen
- **Why**: a deck that already exists keeps its depth, so the chosen depth
  alone would misstate how closely the change was read.
- **Cost**: none beyond a clause in the step report.
- **Enforced at**: `.claude/skills/land-pr/SKILL.md` — `the deck's depth when a recorded one stood`
- **Pinned by**: `.claude/skills/land-pr/tests/test_document.py::test_the_step_report_gives_the_depth_the_deck_was_built_at`

### D10: Keep the recorded depth however another is asked for

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D5
- **Alternatives**:
  - let the recorded depth stand over `--depth` only, as D5 did, and leave a
    depth given in words undefined on an existing page
  - rebuild the page at the depth asked for
- **Why**: a depth in words could otherwise become the agreed depth while
  `explore.json` kept the old one, so the page would be read at one depth and
  held to the limits of another. D5's reason, the reviewer's verdicts, does not
  depend on how the depth was asked for.
- **Cost**: a page cannot be deepened by running the skill again, in words or
  by argument.
- **Enforced at**:
  - `.claude/skills/explore-pr/SKILL.md` — `stands and is the agreed depth: changing it would`
  - `.claude/skills/explore-pr/reference/re-running.md` — `keeps a valid depth it already records`
- **Pinned by**:
  - `.claude/skills/explore-pr/tests/test_documents.py::test_a_recorded_depth_stands_over_the_argument`
  - `.claude/skills/explore-pr/tests/test_documents.py::test_a_moved_head_is_extracted_at_the_recorded_depth`
