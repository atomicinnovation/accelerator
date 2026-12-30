# Build cost baseline

What four past builds of a deck cost, per pass, at the prices in
`scripts/build_cost.py`. Later changes to how decks are built are judged
against these figures.

| Build | PR | Kind | Session | Model | Total | Reading passes | Reading turns per pass | Reading $ per 1,000 lines |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 258-1 | 258 | first build | `afe7c9ce` | Fable 5.2 | $53.69 | 3 | 59.3 | $1.88 |
| 250-1 | 250 | first build | `95bbc373` | Opus 5.5 | $29.09 | 2 | 89.5 | $3.81 |
| 250-2 | 250 | rebuild | `d2abc610` | Fable 5.2 | $51.93 | 3 | 56.7 | $4.60 (A and B only) |
| 264-2 | 264 | rebuild | `0fcd6e34` | Fable 5.2 | $63.02 | 5 | 55.0 | unknown |

Every agent of a build ran on the model named. Opus 5.5's list prices are half
of Fable 5.2's, except for cache reads, which cost the same. So a difference
in dollars between builds on different models is partly a difference in price.

## How the figures were made

Each build is `build_cost.py <session> --json`, run on the local Claude Code
transcript of the session that built it, with the window the explore-pr
cost report used: from the `/explore-pr` invocation to the user's next
request. `baseline.json` keeps each build's window, the workspace copy given
as `--workspace`, and the script's report: figures and the passes' own
short descriptions, never prompts or file contents. The token counts are as
the script printed them; the costs are recalculated from them.

- Dollars are at the list prices read on 2026-12-30. They are estimates, not
  billed amounts.
- Fast mode, US-only inference and web searches are not counted.
- Each saved agent has its five-minute and one-hour cache writes apart. The
  sessions of 250-1 and 264-2 record that the main session wrote only to the
  one-hour cache, and every subagent only to the five-minute one. The
  sessions of 258-1 and 250-2 are gone, so theirs are inferred from that
  pattern. If it did not hold, each of those two totals could be up to about
  $9 too low. 258-1's $1.88 rests on the same inference: if its reading
  passes wrote to the one-hour cache, they cost $2.30 per 1,000 lines. The
  target does not depend on it, because it prices every cache write at the
  five-minute rate.
- 250-1 ran in a session that had done other work first, so its main
  session re-reads that earlier context, and costs more than a build alone
  would.
- Documents written before 2026-12-30 quote build totals about three to six
  times as high as these, and Sonnet passes about 1.5 times as high, because
  the script's prices were wrong.

## When a price changes

A test keeps both saved files in step with the script's prices, so a price
change means recalculating them in the same commit:

1. Read the whole price list again, and set `PRICES_READ_ON` in the script to
   that day. Do this for any change to the prices, a new model included:
   `compare_passes.py` takes equal dates as proof of equal prices. A test
   holds a digest of the prices for each date. Add the new date's digest to
   it, and never change an earlier one.
2. Price each agent's saved tokens with the script's `Turn`, and
   `controlRefused` in `pr-258-rebuild.json` in the same way. This is right
   only for an agent that used one model, at one price for all its turns, as
   every saved agent did. For an agent with two models, or with Haiku 5.5
   turns, whose price depends on each turn's context, run the script on its
   transcript again.
3. Add up the roles and the totals, work out each cost per 1,000 lines
   again, and set each report's `prices`.
4. Correct what `pr-258-rebuild.json` derives from those costs: its goals,
   the reading passes set against 258-1, the comparison's pass dollars and
   verdict, and `buildTotal`.
5. Correct this file, and the sentences in `goals.followUp`,
   `comparison.criteria`, `comparison.decision` and `method`, by hand. No
   test reads them; the tests check only the numbers.

Never alter `cliReportedDollars`: those are Claude Code's own figures. The
test that holds the rebuild's passes to them is true only at the prices of
2026-12-30, so the first change to the Opus 5.5 or Sonnet 5.5 price retires
that test.

## Changed lines are approximate

A pass's changed lines are the lines `data/diff.json` changes in the paths
its `content/files-<pass>.json` lists. The workspaces that survive were
rebuilt after these builds:

- `explore-pr-258` is at head `ff818d3e`, later than 258-1's.
- `explore-pr-250` is at head `9716de6`, from a later build whose passes
  were split differently. It has no `files-c.json`, so 250-2's pass C has
  no lines and its reading figure covers passes A and B alone.
- #264 has no surviving workspace, so its changed lines are unknown.

The total's changed lines are the whole pull request's at the workspace's
head. Treat every cost per 1,000 lines here as approximate. Builds that
write `briefs/bundle-<pass>.json` record their passes' changed lines
exactly.

## Targets

A change to how passes are briefed is judged against 258-1:

- reading passes, production and tests together, cost at least 50% less per
  1,000 changed lines than 258-1's, with both builds' tokens at one model's
  prices and one cache lifetime. At Opus 5.5 prices that is at most $0.56,
  against $1.12;
- passes average 25 turns or fewer, against 59.3.

To work out the dollar figures:

1. The comparison model is the one that the judged build's reading passes ran
   on. If they ran on more than one, take the one that read the most changed
   lines. If its price depends on each turn's context, as Haiku 5.5's does,
   saved totals cannot be priced at it: keep the comparison model used last.
2. Price the saved tokens of both builds at that model's prices in
   `scripts/build_cost.py`, tests passes included, whatever they ran on. Price
   every cache write at the five-minute rate.
3. The target is half of 258-1's figure from step 2. So a new comparison model
   or a new price gives a new target in dollars, and the rule stays the same.
4. Report beside it what the build cost on the models it ran on. That figure
   is not judged.

This removes the difference in price between models, but not the difference in
tokens: another model would use a different number of tokens for the same work.
When a change comes close to the target, consider a new baseline: the old
briefs run on the present model, for the same pull request. Its reading passes
would cost about $21 to $25 if they used as many tokens as 258-1's. It is a
paid run, so it needs the user's approval.

## The measured rebuild of #258

`pr-258-rebuild.json` measures one rebuild of #258 with per-pass bundles,
the compact contract and a tests-and-records pass after each reading pass,
in the same three chapter groups as 258-1. Its passes ran as headless
sessions, gathered as one session's subagents and costed with
`build_cost.py`. It holds both cost reports (Sonnet tests passes, and the
Opus control on groups a and b), the goals against 258-1, and
`compare_passes.py`'s measures and verdict.

The rebuild misses the dollar target. Its reading passes ran on Opus 5.5, so
that is the comparison model. These are both builds' saved tokens at one
model's prices, with every cache write at the five-minute rate, per 1,000
changed lines:

| Prices of | 258-1's reading passes | The rebuild's reading and tests passes | Rebuild against 258-1 |
| --- | --- | --- | --- |
| Opus 5.5 (judged) | $1.12 | $1.25 | 11% more |
| Fable 5.2, 258-1's own model | $1.88 | $2.19 | 16% more |

As they ran, the rebuild's passes cost $1.23, 35% less than 258-1's $1.88. That
is not a measure of the new briefs, because the models differ: 258-1's reading
passes ran on Fable 5.2, and the rebuild's on Opus 5.5, with its tests passes on
Sonnet 5.5. The cache differs too: the rebuild wrote to the one-hour cache,
which costs more than the five-minute one that 258-1's passes used.

Each side is one build, and the tokens are repriced, not measured again. The
figures do not show that the new briefs save money, and they do not show what
the briefs would cost on 258-1's model.

Turns per pass halved, from 59.3 to 29.5, but the rebuild ran six passes
instead of three. The total hardly changed: 177 turns against 178.

The Sonnet tests passes cost 59.8% less than the Opus control, just short of
the comparison's 60% criterion. Before the prices were corrected, the script
put it at 84.4%, which met the criterion. The tests passes stay on Opus, as
first decided: the Sonnet passes had already failed on pin agreement, 81.5%
against at least 85%.
