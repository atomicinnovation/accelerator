---
type: "pr-description"
id: "385"
title: "[PP-1124] Price explore-pr's builds by exact model and cache lifetime"
date: "2026-12-30T09:13:04+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1124"
parent: "work-item:PP-1124"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/385"
pr_number: 385
tags: ["explore-pr", "skills", "build-cost"]
revision: "0217d8b230de0c83e3eee4c619043da2a4067529"
repository: "accelerator"
last_updated: "2026-12-30T09:13:04+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1124] Price explore-pr's builds by exact model and cache lifetime

## Summary

`build_cost.py`, the explore-pr script that works out what a session cost, used old prices and reported about three times the real cost. It also could not read a session whose text holds a Unicode line separator. This PR corrects both, recalculates the saved results, and stops costs at different prices from being compared.

**One earlier result changes.** The Sonnet tests passes in the #258 rebuild cost 59.8% less than the Opus control, not 84.4% less. That just misses the comparison's 60% criterion. The decision to keep Opus for the tests passes stands: Sonnet had already failed on pin agreement, 81.5% against at least 85%.

## Changes

- **Prices by exact model ID** (`scripts/build_cost.py`): 21 model IDs, each with its list price read on 2026-12-30. Any other model stops the script with exit code 2 and a message that names it. Before, any name containing `opus` or `fable` got one old Opus price.
- **Cache writes by lifetime**: five-minute and one-hour writes are each priced at their own rate. A message whose cache writes have no recorded lifetime, or whose lifetimes do not add up, stops the script.
- **Line splitting**: a session is split on the newline alone, so U+2028, U+2029 and U+0085 inside a message no longer break it.
- **Reports say which prices they use**: the date and source are in the JSON and the Markdown. The help text and the README say that fast mode, US-only inference and web searches are not counted.
- **`compare_passes.py` refuses mixed prices**: with `--cost`, two reports must have the same price date. Otherwise it exits with code 2 before it does any work or writes a sample.
- **Saved results recalculated** (`evals/baselines/build-cost/`): token, turn and line counts do not change.

  | Report | Before | After |
  | --- | --- | --- |
  | 258-1 | $151.73 | $53.69 |
  | 250-1 | $162.65 | $29.09 |
  | 250-2 | $153.98 | $51.93 |
  | 264-2 | $187.49 | $63.02 |
  | #258 rebuild | $106.01 | $29.39 |
  | #258 rebuild, Opus control | $22.36 | $5.83 |

- **Targets and documents**: the reading target keeps its rule, half of 258-1's cost, so it is now $0.94 per 1,000 changed lines against $1.88. The rebuild cost $1.23, so it still misses. The README also explains how to recalculate when a price changes. Two estimates in `streaming.md` and `asking.md` cannot be recalculated, so they are marked as the old count.
- **Records**: the work item, plan, reviews and validation for PP-1124, and its Linear sync record. No other item's sync record changes.

## Context

- Work item: `meta/work/PP-1124-wrong-prices-and-line-splitting-in-the-explore-pr-build.md`
- Plan: `meta/plans/2026-12-30-PP-1124-correct-the-build-cost-script-s-prices-and-line-splitting.md`
- Validation: `meta/validations/2026-12-30-PP-1124-correct-the-build-cost-script-s-prices-and-line-splitting-validation.md`
- Prices: https://platform.claude.com/docs/en/about-claude/pricing

## Testing

After the rebase onto `main` at `5d8825a9`:

- [x] `uv run pytest .claude/skills/explore-pr/tests`: 1100 passed
- [x] `mise run fix && mise run check` exits 0
- [x] The prices match the pricing page, read again for the validation
- [x] A separate calculation, without `build_cost.py`, gives the same cost for every saved agent
- [x] The new tests fail against the old scripts and saved results

Before the rebase:

- [x] The bare `mise run` exited 0. **This run predates the rebase and was not repeated.** The rebase brought in no change to explore-pr. After that run, only Markdown under `meta/`, one paragraph in the build-cost README and the Linear sync record changed on this branch.

The explore-pr tests run in no `mise run` or CI lane, so CI does not cover them.

## Notes for Reviewers

- **Cost limits**: a limit stated "by `build_cost.py`" before this change means about a third of that amount now.
- **Old saved reports**: a cost report saved outside the repository has no price date, so `compare_passes.py` refuses it until it is produced again.
- **Inferred cache lifetimes**: the sessions of 258-1 and 250-2 are gone. Their lifetimes follow the pattern of 250-1 and 264-2. If that is wrong, each total is up to about $9 too low. The README says so.
- **Price changes**: a new price makes the tests fail until the saved results are recalculated in the same commit. The first change to the Opus 5.5 or Sonnet 5.5 price also retires the test against Claude Code's own figures.
- **Old figures elsewhere**: merged plans and PR descriptions keep the figures they were written with, including the 84% saving. The README warns about this.
- **Overlap with #382**: both PRs change `reference/asking.md`, in different sections, and `last-sync.json`. That file is one line, so whichever PR merges second will need to resolve a conflict in it.
