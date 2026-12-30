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
revision: "217b56e3197db9101902eef96ef833896b609b2a"
repository: "accelerator"
last_updated: "2026-12-30T13:00:42+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1124] Price explore-pr's builds by exact model and cache lifetime

## Summary

`build_cost.py`, the explore-pr script that works out what a session cost, used old prices and reported about three times the real cost. It also could not read a session whose text holds a Unicode line separator. This PR corrects both, recalculates the saved results, and stops costs at different prices from being compared.

**One earlier result changes.** The Sonnet tests passes in the #258 rebuild cost 59.8% less than the Opus control, not 84.4% less. That just misses the comparison's 60% criterion. The decision to keep Opus for the tests passes stands: Sonnet had already failed on pin agreement, 81.5% against at least 85%.

**The #258 rebuild's 35% saving is not a measure of its new briefs.** The two builds ran on different models. The same saved tokens at one model's prices, with the same cache lifetime, cost 11% (Opus 5.5) to 16% (Fable 5.2) more in the rebuild than in 258-1. This is a guide only: another model would use a different number of tokens, and each side is one build.

## Changes

- **Prices by exact model ID** (`scripts/build_cost.py`): 21 model IDs, each with its list price read on 2026-12-30. Any other model stops the script with exit code 2 and a message that names it. Before, any name containing `opus` or `fable` got one old Opus price.
- **Cache writes by lifetime**: five-minute and one-hour writes are each priced at their own rate. A message whose cache writes have no recorded lifetime, or whose lifetimes do not add up, stops the script.
- **The price date moves with the prices**: a test holds a digest of the prices for each date, so a changed price or a new model fails a test that says to change the date. The README and the unknown-model message say so too.
- **Line splitting**: a session is split on the newline alone, so U+2028, U+2029 and U+0085 inside a message no longer break it. A session that is not valid UTF-8 is named and exits with code 2 instead of a traceback.
- **Reports say which prices they use**: the date and source are in the JSON and the Markdown. The help text and the README say that fast mode, US-only inference and web searches are not counted.
- **`compare_passes.py` refuses costs that do not compare**: with `--cost`, two reports must have the same price date, and the treatment must have every tests pass that the control has. Otherwise it exits with code 2 before it does any work or writes a sample. A missing pass used to count as a saving.
- **Saved results recalculated** (`evals/baselines/build-cost/`): token, turn and line counts do not change.

  | Report | Before | After |
  | --- | --- | --- |
  | 258-1 | $151.73 | $53.69 |
  | 250-1 | $162.65 | $29.09 |
  | 250-2 | $153.98 | $51.93 |
  | 264-2 | $187.49 | $63.02 |
  | #258 rebuild | $106.01 | $29.39 |
  | #258 rebuild, Opus control | $22.36 | $5.83 |

- **The cost target is judged at one model's prices**: the user decided this on 2026-12-30. The target is still half of 258-1's reading cost per 1,000 changed lines. Both builds' tokens are now priced at the model that the judged build's reading passes ran on, with every cache write at the five-minute rate. At Opus 5.5 prices that is at most $0.56 against $1.12. The rebuild is at $1.25, so it misses. Its cost as it ran, $1.23 against $1.88, stands beside it and is not judged.
- **Documents**: The README now names each build's model, gives the rule for choosing the comparison model and says what the figures cannot show. It also explains how to recalculate when a price changes. Two estimates in `streaming.md` and `asking.md` cannot be recalculated, so they are marked as the old count.
- **Records**: the work item, plan, reviews and validation for PP-1124, and its Linear sync record. No other item's sync record changes.

## Context

- Work item: `meta/work/PP-1124-wrong-prices-and-line-splitting-in-the-explore-pr-build.md`
- Plan: `meta/plans/2026-12-30-PP-1124-correct-the-build-cost-script-s-prices-and-line-splitting.md`
- Validation: `meta/validations/2026-12-30-PP-1124-correct-the-build-cost-script-s-prices-and-line-splitting-validation.md`
- Prices: https://platform.claude.com/docs/en/about-claude/pricing

## Testing

After the review fixes and the rebase onto #380:

- [x] `uv run --frozen pytest .claude/skills/explore-pr/tests`: 1130 passed
- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0 at the top of the stack, #390, which holds this PR's commits. Only the stack's PR descriptions changed after that run
- [x] The five faults that the review found the tests let pass now each fail a test
- [x] The prices match the pricing page, read again for the validation
- [x] A separate calculation, without `build_cost.py`, gives the same cost for every saved agent
- [x] The tests of new behaviour fail against the old scripts and saved results

The explore-pr tests run in no `mise run` or CI lane, so CI does not cover them.

## Notes for Reviewers

- **Stacked, and merged together through #390.** #388, #386, #380, #385, #389, #383, #387 and #390 are stacked in this order on #384. This PR sits on #380 and holds the commits below it until they merge. #390 is merged with a merge commit, which brings all eight to `main`.
- **Limits of the cost target**: pricing at one model removes the difference in price, not the difference in tokens. Another model would use a different number of tokens for the same work. A new baseline on the present model would cost about $21 to $25 for its reading passes. It is considered only when a change comes close to the target, and it needs the user's approval, because it is a paid run.
- **Cost limits**: a limit stated "by `build_cost.py`" before this change means less now, by an amount that depends on the model. In the saved builds, Fable 5.2 costs came down by 2.8 to 3.0 times, Opus 5.5 costs by 3.8 to 5.6 times, and Sonnet 5.5 passes by about 1.5 times.
- **Old saved reports**: a cost report saved outside the repository has no price date, so `compare_passes.py` refuses it until it is produced again.
- **Inferred cache lifetimes**: the sessions of 258-1 and 250-2 are gone. Their lifetimes follow the pattern of 250-1 and 264-2. If that is wrong, each total is up to about $9 too low, and 258-1's $1.88 as it ran would be $2.30. The target does not depend on them. The README says so.
- **Price changes**: a new price makes the tests fail until the saved results are recalculated in the same commit. A new model does so too, because it moves the price date. The first change to the Opus 5.5 or Sonnet 5.5 price also retires the test against Claude Code's own figures.
- **Old figures elsewhere**: merged plans and PR descriptions keep the figures they were written with, including the 84% saving. The README warns about this.
- **Overlap with #382**: both PRs change `reference/asking.md`, in different sections. #382 is below this PR in the stack, so both changes are in place.
