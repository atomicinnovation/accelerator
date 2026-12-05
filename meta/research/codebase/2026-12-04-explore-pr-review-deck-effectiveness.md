---
type: "codebase-research"
id: "2026-12-04-explore-pr-review-deck-effectiveness"
title: "How much faster do explore-pr decks make review, and where to invest next"
date: "2026-12-04T13:04:59+00:00"
author: "Toby Clemson"
producer: "claude-code"
status: "complete"
topic: "Effectiveness of explore-pr review decks for medium-to-large pull requests"
tags: ["research", "explore-pr", "code-review", "skills", "design-thinking"]
revision: "2c60b6ab8df48189c5871dbac5c5f663d6a758b0"
repository: "accelerator"
last_updated: "2026-12-05T17:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How much faster do explore-pr decks make review, and where to invest next

## Question

Do `explore-pr` decks make complete review of medium-to-large pull requests
faster, and do they leave the reviewer understanding the change? Where would
further investment in the skill pay off?

The review practice the deck has to serve is complete: **every finding,
decision and invariant, and every changed line**. The PRs are ones the
reviewer's own agent wrote, ones other people's agents wrote, and ones
humans wrote. The scorecard is balanced across reviewer time, durable
understanding, defects caught, and the token cost of building the deck.

## Evidence

- The skill at `.claude/skills/explore-pr/`. It holds about 9,800 lines:
  `assets/page.html` (3,465), `scripts/build.py` (2,503), an 827-line
  content model, two pass briefs, 15 page modules and 9 scripts.
- The workspaces for PR #215, #250 and #258 under `.accelerator/tmp/`.
- The PR #258 deck. Its review is **in progress**: 142 records, saved 29 Nov
  to 4 Dec.
- The PR #250 deck, whose review is **complete** (the PR merged on
  26 Nov), with 263 records.
- The reviewer's own account of the review (taken through interview).
- Token use per run, taken from the local session transcripts.

### What the reviewer reported

- **Practice**: reviews every finding, decision and invariant, and every
  line.
- **Pains**: *too much to read*, and the *token cost* of building. Trust in
  the deck's claims and turning verdicts into actions were not pains.
- **Verdicts** mostly mean "genuinely understood". They also serve as a
  progress marker.
- **When a stop is not enough**, the reviewer wants the surrounding file
  and the definitions of what the snippet names.
- **All four layers are worth keeping**: overview, design article, tour,
  and findings and invariants.

### Where a complete review of #258 spends its reading

| Layer | Lines added | Share | Added lines inside stops | Explanation |
|---|---|---|---|---|
| Production Rust | 3,071 (2,756 + 315 inline tests) | 18% | 1,462 (48%) | ≈34,000 words across six chapters, design and findings |
| Tests and fixtures | 8,055 | 46% | 388 (5%) | one chapter ("proof", ≈3,900 words), plus one sentence per file |
| Records (`meta/`: plan 2,458, research, reviews, work item, PR description) | 5,933 | 34% | 0 | one sentence per file |
| Skills, docs, build | 474 | 3% | 286 | within stops |
| **Total** | **17,533** | | **2,136 (12%)** | ≈39,500 words |

Figures are counted from the deck's `data/diff.json`, which holds 17,533
added lines; GitHub's summary reports 17,496. "Inside stops" counts each
added line once. The 81 stops *show* 2,624 lines in all, but that includes
unchanged context and overlaps between stops.

The 111 file summaries together come to 1,144 words. The deck's prose is
about 3 h 20 min of reading at 200 words a minute. About 86% of it
explains the fifth of the lines that are production code. The four-fifths
that are tests and records get one chapter and a sentence per file. PR
#250 shows the same shape (1,346 lines shown at stops, context included,
of 9,826 added; ≈18,400 words). Its workspace has since been rebuilt at a
later head, so its added lines inside stops cannot be recounted.

Lines added are a poor measure of a PR's size. #258 is a 2.8k-line
production change, with 8k lines of tests that pin it and 6k lines of
process records about it.

### How a review runs

**#258, mid-review.** The order of work is clear from the records. First,
decisions were judged from the Design article: 36 of 39 so far, 30 agree
and 6 question. Then the core mechanism was toured stop by stop: services,
pacing and engine complete, and doi under way. Findings were triaged where
they were attached to stops. A recheck followed after the head moved. Each
of the six decisions marked "question" corresponds to a finding later
triaged fix-now, for example holding the slot through backoff (R1-12,
P-engine-01) and failing open on the pacing lock (P-pacing-01, R1-18). The
prior review held five duplicate pairs (R1-07/R1-20, R1-09/R1-23,
R1-10/R1-26, R1-11/R1-31, R1-12/R1-34), and each pair was triaged twice.

**#250, complete.** The PR merged on 26 Nov, and the review has 263
records, all at one head.

| | |
|---|---|
| Sittings | 8, over 23–26 Nov |
| Active time | ≈5 h 24 min (time between first and last save in each sitting; a lower bound) |
| Lines marked read | ≈9,300 of 9,826 added: 1,610 via stops, 6,690 via file verdicts, 1,018 via line marks |
| Verdicts | decisions 37 (36 agree, 1 question); invariants 30 (6 question); stops 61 (1 issue); findings 70 (34 fix-now, 36 reject); chapters 7; files 27 |
| Notes with text | 2 |

The order of work was the same as #258's. Decisions came first: 27 of 37
in the first three sittings, before any stop. Then each chapter's stops
and findings were worked together, and the chapter was closed with its
verdict. File and line marks came last.

Two bursts stand out. At 26 Nov 00:43, **nine file verdicts carry the same
millisecond**, claiming 4,450 lines, mostly whole `meta/` records: a bulk
confirmation. The final sitting ended with **a 7-minute sweep** of 46 file
and line marks claiming 2,240 more lines. Marking is not reading. Either
the lines were read elsewhere (the tour, an editor, the earlier
sittings), or they were confirmed in bulk on trust. Either way, the deck
was not where those lines were read with understanding.

## Cost

Measured from the local session transcripts: 24 runs across 11 PRs. The
dollar figures are estimates at list prices ($/M tokens: input 15, cache
write 18.75, cache read 1.50, output 75). `claude-fable-5-2` is priced as
Opus-class; that is an assumption, and it covers about $913 of the total.

| | |
|---|---|
| All runs | ≈ $3,930 |
| Full build with reading passes (16 runs) | median **$167**, range $93–$596; median 46 min active |
| Quick build, no subagents (#181) | $14–$23 |
| Head moved, re-anchored (#258-4) | $33, 10 min |
| #258 to date | $152 build + $45 prose rewrite + $4 refresh + $33 head move ≈ **$234** |
| #250 to date | $163 build + $154 rebuild ≈ $317 |

**Where it goes:**
- **By phase:** subagents **77%**, made up of reading passes 67%, design
  passes 9% and others 1%. Recon and briefing 6%, orchestration and
  overview 7%, the build-warning fix loop and smoke checks **6%**,
  delivery 3%.
- **By token type:** cache reads **62%** of dollars, output 21%, cache
  writes 17%.
- **Turns:** a reading pass runs 30–170 API calls. Each one re-reads the
  pass's whole context, meaning the contract, the brief, the examples and
  every file read so far. That is why cache reads dominate.
- **Models:** every run used the most expensive class. No pass ran on a
  cheaper model.
- **Rebuilds:** they cost as much as first builds ($93–$246). Most were
  driven by developing the skill, not by the PR. #178 was built four
  times for $1,472.

**What this means.** The cost is in the reading passes' *standing context
multiplied by their turns*, not in their output, and not in verification.
The levers, in order:

1. Fewer turns per pass. Give each pass a pre-extracted bundle of its
   hunks and the files around them, rather than making 100 tool calls to
   gather them.
2. A smaller standing context: a schema instead of the 827-line contract.
3. A cheaper model where the work is mechanical, or where the code is
   tests and records.
4. Not sending tests and records to a reasoning pass at all, where a
   deterministic grouping does the job.

The fix loop and the screenshots are not worth optimising for cost.

At about $150–$250 a PR, the deck pays for itself if it saves its reviewer
an hour or so. The real question is whether it does. That is why
measuring pace (proposal 13) comes before spending more.

## Strengths: what to protect

1. **Design first matches how the reviewer works.** On both #250 and #258,
   decisions were judged before any stop. The questioned decisions were the defects,
   which makes a decision verdict a fast early signal.
2. **Trust was earned.** Model-written explanations usually fail on trust,
   and the reviewer did not name it as a pain. The reason is the build:
   anchors are copied from the code, every reference is resolved, and the
   build exits 1 while any warning remains. It is the hardest part to
   rebuild, and the part to keep.
3. **Prior findings are re-checked adversarially, not just relayed.** Of
   review 1's 58 entries, 19 no longer held, 30 were confirmed and 9 held
   in part.
4. **Line coverage is shared across views.** A stop's verdict marks its
   lines read in All files, so a line is not read twice. This is exactly
   what an every-line reviewer needs, and verdicts survive head moves
   across fix rounds.
5. **Simulators** make timing and decision logic runnable, which prose
   cannot do.
6. **"Say what the code cannot"**, with the deletion test, is the right
   rule for a sentence.

## Weaknesses: where time and tokens go

1. **Explanation is inverse to reading volume.** Stops contain 48% of the
   added production lines (1,462 of 3,071), with about 370 words per stop.
   Tests and records, 80% of the reading, get one chapter and about 10
   words a file. About 15,400 added lines (88%) are left for after the
   guided part ends, in tree order, with no narrative. On #250 those were marked in bulk at the end.
2. **Prose adds to reading time rather than replacing it.** Someone who
   reads every line reads the code at a stop *and* its 370 words. Prose
   pays for itself only where it makes the code faster to understand: why
   a shape was chosen, what breaks, what to check. Restating structure the
   figures already show, or repeating a decision in the article, the
   chapter strip, the stop, the catalogue and Readiness, costs time.
3. **Every stop gets the same density.** Fit, why, risk, checks and focus
   on every stop, whatever is at stake. In the screenshots the prose column
   is two to four times as tall as the code beside it.
4. **The keyhole.** A stop is an excerpt. "in file" exists, but nothing
   shows a definition or the enclosing function in place, which is where
   the reviewer said a snippet failed them.
5. **The diff hides what did not really change.** #258 moved `fetch_arxiv`'s
   body into a generic engine, and moved the ports out of `fetch`. A
   line-by-line diff shows moved code as deleted and added, so a reviewer
   reads it twice to confirm it is unchanged.
6. **Tests are read one by one.** 8,000 lines of tests are mostly families
   of near-identical cases. Nothing groups them by what they pin or shows
   how cases differ.
7. **The whole deck is built before any of it is read.** On #258 the
   reviewer started with the design and decisions, yet waited for and paid
   for every chapter, ledger row and screenshot first.
8. **Time estimates are not credible.** The model writes them; nothing
   computes them from the content or from the reviewer's own pace.
9. **Nothing measures outcomes.** `evals/evals.json` checks that the
   process was followed. Nothing checks whether review got faster or
   caught more.
10. **For agent-written PRs, the reasons are reconstructed, not captured.**
    The plan (2,458 lines in #258) and the implementing agent knew why. The
    deck pays a reading pass to infer it again, and marks as questions
    whatever it cannot source.

## The hard part

For someone who reads every line, **the deck cannot save time by letting
them skip. It can only save time by making each line faster to read with
understanding**. The counterintuitive part is where that saving lies. It is
not mainly in better explanations of the hard production code: that gets
read slowly and carefully whatever the deck says. It is in the large,
easy-but-voluminous parts: tests, fixtures, records and moved code. There,
the right grouping or a machine-checked claim ("these 40 cases differ only
in the input", "this block moved unchanged") turns minutes into seconds.
The deck currently spends its effort the other way round.

## Reframe

**Point of view.** A reviewer who reads every line of a large change, often
written by an agent, needs every line read *with its purpose known*, in an
order that builds the mental model. They also need the reading to go
fastest where the stakes are lowest. Their attention is the scarce
resource; tokens are the second.

**How might we…**

- give every changed line a place in the reading order, not just the 12%
  at stops?
- make tests, fixtures, records and moved code verifiable in bulk?
- let the reviewer leave the keyhole without leaving the deck?
- start the review in minutes, while the rest builds?
- reuse the reasoning the implementing agent already did?
- know a deck's effect on pace and catch rate?

## Proposals, ranked

Effort is S (days), M (one to two weeks) or L (several weeks). Impact is
scored on the four measures: **T**ime, **U**nderstanding, **D**efects,
**C**ost. ● is strong, ◐ is some, and a blank is none.

### Tier 1: sharpen the current deck

| # | Proposal | Effort | T | U | D | C |
|---|---|---|---|---|---|---|
| 1 | **Prose density by stakes, with a budget** | S–M | ● | ◐ | | ● |
| 2 | **Context in place** | M | ● | ● | ◐ | |
| 3 | **Move- and rename-aware diff** | S–M | ● | ◐ | ◐ | |
| 4 | **Merge duplicate prior findings** | S | ◐ | | | ◐ |
| 5 | **Pace and ETA from the reviewer's own records** | S | ◐ | | | |
| 6 | **A cheaper build** | S–M | | | | ● |

1. **Prose density by stakes, with a budget.** Give each stop a weight.
   *Essential* stops (those that enforce a decision or invariant, or carry
   a high risk) keep fit, why, risk and checks. *Supporting* stops get one
   line and a focus. Never restate a decision a stop carries; the strip
   links it. The build caps prose by depth. The aim is not less reading of
   code; it is that every remaining sentence makes code faster to read.
2. **Context in place.** At any stop or hunk, open the enclosing function
   or the whole file with the range highlighted. Make every identifier
   defined in the head tree peekable to its definition, in the popovers
   the page already uses. A symbol index from `head/`, built with
   tree-sitter or ctags, is cheap at build time. This answers the gap the
   reviewer named.
3. **Move- and rename-aware diff.** At extract time, detect blocks moved
   between files or within one (as `git diff --color-moved` and
   `difftastic` do). Show a moved block as moved, with only its internal
   changes highlighted, and let one verdict cover it. In #258 the engine
   refactor is mostly moves.
4. **Merge duplicate prior findings.** Have `parse_review.py` cluster
   findings by location and title similarity, so one triage covers each
   cluster.
5. **Pace and ETA from the reviewer's own records.** The store already
   knows the lines marked read and when. Show lines per active hour for
   each layer, and the time remaining at that pace. Use the same pace for
   the overview's path times instead of the model's guess.
6. **A cheaper build**, aimed where the money goes: reading-pass turns
   multiplied by standing context.
   - Hand each pass a pre-extracted bundle (its hunks, their enclosing
     functions, the base copies) so it reads one file, not dozens.
   - Replace the 827-line prose contract with a JSON Schema and one
     example.
   - Trial a cheaper model on the passes for tests and records, and on
     `files.json` and the ledger. Keep the strongest model for the design
     pass and the production chapters.

   The build's anchor checks bound what a weaker model can get wrong
   about lines, though not about reasons. So compare the decks before
   switching.

### Tier 2: guide every line, not 12% of them

| # | Proposal | Effort | T | U | D | C |
|---|---|---|---|---|---|---|
| 7 | **A reading plan over every changed line** | L | ● | ● | ● | |
| 8 | **Tests read by what they pin** | M | ● | ● | ● | ◐ |
| 9 | **Verified bulk regions** | M | ● | | | |
| 10 | **A streamed deck** | M | ● | | | ◐ |

7. **A reading plan over every changed line.** Assign every hunk to a
   passage in reading order, with nothing left over for "the rest". Make
   the tour margin notes on whole files rather than excerpts. A passage
   carries a note in proportion to its stakes: most get a line ("wires
   `Service` into the CLI; no logic"), a few get the full treatment. All
   files and the tour become two views of one plan. This removes the
   keyhole and the cold reading of the remaining 88%, and it keeps
   shared line coverage.
8. **Tests read by what they pin.** Group test code by the invariant,
   decision or acceptance criterion it pins; the content already names
   these. For a family of similar tests, show the shared skeleton once and
   the cases as a table of what differs. Explain helpers and fixtures once,
   where they are first used. Flag what no test pins. Tests are 46% of
   #258's lines, so this is the largest single lever on time.
9. **Verified bulk regions.** #250's review already confirmed nine
   `meta/` records, 4,450 lines, in one bulk verdict. This proposal makes
   that a checked claim rather than an act of trust: some regions can be
   confirmed rather than read, on a claim the build checks. Examples: records already reviewed
   in an earlier phase (`meta/reviews/plans/…` exists for #258's plan),
   generated snapshots such as `public-api.txt`, fixtures checked by their
   tests, and blocks moved unchanged. Present the claim and its evidence,
   and let one verdict cover the region. The reviewer still sees every
   line; they confirm a claim instead of reading from nothing.
10. **A streamed deck.** Publish the design article, decisions and
    re-checked findings first, in 10–15 minutes, since that is where the
    reviewer starts. Chapters and passages publish as they finish. The
    review starts sooner. The tokens are the same, unless a review stops
    early.

### Tier 3: rethink the review loop

| # | Proposal | Effort | T | U | D | C |
|---|---|---|---|---|---|---|
| 11 | **Reviewable by construction, for agent-written PRs** | L | ● | ● | ◐ | ● |
| 12 | **Ask the deck** | M–L | ◐ | ● | ◐ | ◐ |
| 13 | **Measure decks** | M | (enables all) | | | |

11. **Reviewable by construction.** Have `implement-plan` keep a decision
    log as it works (each choice, the alternatives, why, where it is
    enforced) and commit by concept. `explore-pr` then *verifies* that log
    against the code rather than reconstructing it, and By commit becomes
    a reading plan in its own right. A PR without a log, such as a
    colleague's, falls back to reconstruction. The deck then becomes an
    audit of the agent's own account.
12. **Ask the deck.** Let the reviewer ask questions at any stop or
    passage. Artifact comments reach Claude, which answers anchored to the
    code, and good answers are folded back into the deck. Tokens go on
    questions actually asked rather than on prose written in advance.
13. **Measure decks.** The records already hold the essentials: lines read,
    when, and by which view. Report pace for each layer, and compare pace
    and the findings raised across decks built with and without each
    change above. Add an eval PR with seeded defects to measure catch
    rate. Without this, the proposals above cannot be ranked on evidence.

## Recommended investment order

1. **Measure pace first** (5, and the cheap half of 13), using #250 as the
   baseline. Ship 1, 3, 4 and 6 alongside: these are days of work, and
   they cut both reading and tokens.
2. **Add 2 and 8.** Context in place answers the gap the reviewer named;
   tests by what they pin attacks the largest block of reading.
3. **Build 7**, the reading plan over every line: the structural change
   that guides the remaining 88%. Fold 9 into it.
4. **Pilot 11 on the next PR an agent implements.**
5. **Add 10 and 12** once 7 has settled what a passage is.

## Open questions

- Where are the lines outside the tour actually read? #250's closing
  7-minute sweep marked 2,240 lines. If they are read in an editor, the
  deck should meet the reviewer there (proposals 2 and 7). If they are
  confirmed on trust, that trust should rest on checked claims
  (proposal 9).
- Should records under `meta/` count as part of the PR review? Plans,
  research and reviews have usually been reviewed in their own phase.
- Would a cheaper model for the reading passes keep the reasons as sound
  as the anchors? Only a side-by-side comparison can say.
