---
type: "work-item"
id: "PP-1124"
external_id: "PP-1124"
aliases: ["draft-e1regc"]
title: "Wrong Prices and Line Splitting in the explore-pr Build Cost Script"
date: "2026-12-30T08:01:54+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "bug"
priority: "medium"
tags: ["explore-pr", "skills", "build-cost"]
last_updated: "2026-12-30T08:01:54+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1124: Wrong Prices and Line Splitting in the explore-pr Build Cost Script

**Kind**: Bug
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

`build_cost.py`, the explore-pr script that works out what a Claude Code
session cost, uses old prices and reports about three times the real cost. It
also cannot read a session whose text holds a Unicode line separator. Spending
limits and the skill's cost targets rest on its figures, so both are misleading.

## Context

The script had counted 111.59 USD for runs on `claude-opus-5-6` that Claude Code
itself counted as about 32 USD. On 2026-12-30 (UTC) the user decided to repair
it: each model gets its present list price, with the date and source; a model
the script does not know stops it with a clear message; and a session is split
on the newline alone, with a test to prove it.

There are three causes:

- **Old prices.** Opus is priced at 15 and 75 USD per million input and output
  tokens. The list price of Opus 5.6 is 4 and 20.
- **Price by a part of the name.** Any model whose name contains `opus` or
  `fable` gets the one Opus price, although these models now have five
  different list prices. A future model would get a wrong price without a
  word.
- **One cache-write price.** Every cache write is priced at the five-minute
  rate. Main sessions write to the one-hour cache, which costs 1.6 times as
  much. The session files record which was used.

The saved measurement of #258 confirms the diagnosis. With the current list
prices and the recorded cache lifetime, its reading pass a comes to 5.28 USD,
which is what Claude Code reported. The script had counted 20.63 USD.

Two saved results hold the script's figures. `baseline.json` has four past
builds, each labelled by its pull request and a build number: 258-1, 250-1,
250-2 and 264-2. `pr-258-rebuild.json` has one later build, called the #258
rebuild here, which is not 258-1.

These use the script's figures:

| User | What it uses |
| --- | --- |
| `scripts/compare_passes.py` | The dollars of two saved cost reports, compared as a ratio against a 60% criterion |
| `evals/baselines/build-cost/` | Two saved results and a README with targets in dollars, all at the old prices |
| `reference/streaming.md` | "About $12–30 (7–18%) to a build's median of $167" |
| `reference/asking.md` | "About $1–3 a question" and "about $2 for the build and publish" |
| `reference/page.md` | Describes the script and the baselines; holds no figure |

## Requirements

**To reproduce the wrong cost**: run `build_cost.py` on a session that used
`claude-opus-5-6`. It reports Opus tokens at 15 and 75 USD per million; it
should use 4 and 20.

**To reproduce the reading failure**: run it on a session with an assistant
message whose text holds U+2028, U+2029 or U+0085 as itself, not as an escape.
It stops with "line 1 is not JSON" and exit code 2; it should read the session.

**The repair**:

- Price each model by its exact ID, from the prices below, and keep their
  source and the date they were read beside them.
- Stop with a message that names the model when it has no price, as today.
- Price each cache write by the lifetime the session records.
- Split a session on the newline character alone.
- Put the price date and source in every report, and refuse to compare reports
  whose price dates differ. The date stands for the whole set of prices: it
  changes whenever any price does.
- Say in the script's help text and in the baselines' README that fast mode,
  US-only inference and web searches are not counted.
- Recalculate the two saved results, and correct or mark every other figure
  that came from the old prices.

**Prices**, in USD per million tokens, read on 2026-12-30 from
https://platform.claude.com/docs/en/about-claude/pricing:

| Model ID | Input | Cache write, 5 min | Cache write, 1 hour | Cache read | Output |
| --- | --- | --- | --- | --- | --- |
| `claude-fable-5-2`, `claude-mythos-5-2` | 8 | 10 | 16 | 0.20 | 40 |
| `claude-fable-5-1`, `claude-mythos-5-1` | 10 | 12.50 | 20 | 0.25 | 50 |
| `claude-fable-5`, `claude-mythos-5` | 10 | 12.50 | 20 | 1 | 50 |
| `claude-opus-5-6`, `claude-opus-5-5` | 4 | 5 | 8 | 0.20 | 20 |
| `claude-opus-5`, `claude-opus-4-8`, `claude-opus-4-7`, `claude-opus-4-6`, `claude-opus-4-5`, `claude-opus-4-5-20251101` | 5 | 6.25 | 10 | 0.50 | 25 |
| `claude-sonnet-5-6`, `claude-sonnet-5-5` | 2 | 2.50 | 4 | 0.10 | 10 |
| `claude-sonnet-5` | 2 | 2.50 | 4 | 0.20 | 10 |
| `claude-sonnet-4-6` | 3 | 3.75 | 6 | 0.30 | 15 |
| `claude-haiku-5-5`, prompt up to 100,000 tokens | 0.10 | 0.125 | 0.20 | 0.01 | 0.50 |
| `claude-haiku-5-5`, prompt over 100,000 tokens | 0.50 | 0.625 | 1 | 0.05 | 2.50 |
| `claude-haiku-4-5`, `claude-haiku-4-5-20251001` | 1 | 1.25 | 2 | 0.10 | 5 |

**Out of scope**:

- Prices for models that Anthropic has retired from its own API, such as Sonnet
  4.5 and Opus 4.1. They stop the script like any unknown model.
- Counting the extra charges for fast mode, US-only inference and web searches.
- Merged plans, pull request descriptions and research documents that quote old
  figures. They record what was measured at the time.

## Acceptance Criteria

- [x] Given one turn of any model in the table, when its cost is calculated,
      then each kind of token is priced at that model's rate. A
      `claude-haiku-5-5` turn uses the higher rates only when its input, cache
      writes and cache reads together exceed 100,000 tokens.
- [x] Given a turn that wrote to both caches, when its cost is calculated, then
      the five-minute and one-hour writes are each priced at their own rate. A
      turn with cache writes but no recorded lifetime stops the script with
      exit code 2 and a message that says so.
- [x] Given the token counts of reading pass a of the #258 rebuild (68 input,
      249,651 one-hour cache writes, 4,870,216 cache reads and 115,218 output on
      `claude-opus-5-5`), then the cost is 5.2759 USD to four decimal places, as
      Claude Code reported.
- [x] Given a session that used a model not in the table, including one whose
      name contains a listed ID or family, such as `claude-opus-5-60` or
      `claude-opus-9`, then the script prints no report, names the model and
      exits with code 2.
- [x] Given a session whose text holds U+2028, U+2029 and U+0085 unescaped,
      then the script reads it and counts its usage. A test proves each
      character.
- [x] Every report, as JSON and as Markdown, gives the date and source of its
      prices.
- [x] Given two cost reports whose price dates differ, or either of which has
      none, when `compare_passes.py --cost` reads them, then it stops with a
      non-zero exit code. Its message gives each report's date, or says that it
      has none, and says to run `build_cost.py` again for the older one.
      Reports with the same date still compare, unless the treatment's lacks a
      tests pass that the control's has: then it stops and names the pass.
- [x] `baseline.json` and `pr-258-rebuild.json` hold costs at the current prices
      and give their price date. A test recalculates every saved agent's cost
      from its saved tokens and fails if it differs from the saved cost, so a
      later price change cannot leave them behind.
- [x] Each saved agent holds its five-minute and one-hour cache writes
      separately. In `baseline.json` the main sessions have only one-hour
      writes and the subagents only five-minute writes. In
      `pr-258-rebuild.json` every pass has only one-hour writes. The build
      totals are then 53.69, 29.09, 51.93 and 63.02 USD for 258-1, 250-1, 250-2
      and 264-2, and 29.39 USD for the #258 rebuild without its control.
- [x] The README of the build-cost baselines gives the recalculated figures and
      targets, and says which builds' cache lifetimes are inferred. The dollar
      target is at most half of 258-1's cost per 1,000 changed lines. Both
      builds' tokens are priced at one model's prices, the model of the judged
      build's reading passes, with every cache write at the five-minute rate. At
      Opus 5.5 prices that is 0.56 USD against 1.12 USD, and the #258 rebuild
      misses it at 1.25 USD. The cost as the builds ran, 1.23 USD against 1.88
      USD, stands beside it and is not judged. The README says that another
      model would use a different number of tokens, and that a new baseline is a
      paid run that needs the user's approval. No old
      dollar figure remains in it, `streaming.md` or `asking.md` unless it is
      marked as being at the old prices.
- [x] The script's help text and the baselines' README say that fast mode,
      US-only inference and web searches are not counted.

## Open Questions

- None that hold up the work.

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- The saved results are recalculated, not only marked, because each holds token
  counts for one model per agent.
- The sessions of builds 258-1 and 250-2 are no longer on this machine, so
  their cache lifetimes cannot be read. They are taken to follow the pattern of
  250-1 and 264-2, where the main session wrote only to the one-hour cache and
  every subagent only to the five-minute cache. If that is wrong, their totals
  are too low by up to about 9 USD each.

## Technical Notes

- `PRICES`, `PRICE_CLASS_OF`, `price_of`, `turn_of` and `entries_of` in
  `.claude/skills/explore-pr/scripts/build_cost.py` hold the faults. A session
  records cache lifetimes in `usage.cache_creation`, as
  `ephemeral_5m_input_tokens` and `ephemeral_1h_input_tokens`.
- The passes of the #258 rebuild ran as main sessions of their own, so all
  their cache writes are one-hour writes.
- At the current prices, the Sonnet tests passes of the #258 rebuild cost 59.8%
  less than the Opus control, not 84% less. That misses the 60% criterion. The
  decision to keep Opus for those passes stands: it had already failed on
  another criterion.
- `export_commits.py` and `export_trees.py` also call `splitlines()` on lines of
  JSON, but on bytes, which split only at `\n` and `\r`. They do not have this
  fault and need no change.

## Drafting Notes

- The cache-lifetime repair is included because the decision asks for each
  model's present list price with cache prices included, and the script cannot
  reproduce Claude Code's figures without it.
- "Does not know" is read as "the exact model ID is not in the table".
- Priority is medium: no product code is affected, but the figures guide
  spending limits.

## References

- Prices: https://platform.claude.com/docs/en/about-claude/pricing (read
  2026-12-30)
- Model IDs: https://platform.claude.com/docs/en/models/overview (read
  2026-12-30)
- Saved measurement:
  `.claude/skills/explore-pr/evals/baselines/build-cost/pr-258-rebuild.json`
