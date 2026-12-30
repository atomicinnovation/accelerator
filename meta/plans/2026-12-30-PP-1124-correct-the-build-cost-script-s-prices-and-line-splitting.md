---
type: "plan"
id: "2026-12-30-PP-1124-correct-the-build-cost-script-s-prices-and-line-splitting"
title: "Build Cost Script Prices and Line Splitting Implementation Plan"
date: "2026-12-30T08:05:50+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1124"
parent: "work-item:PP-1124"
reviewer: "Toby Clemson"
tags: ["explore-pr", "skills", "build-cost"]
revision: "e97d0e5ab79c977fc3b6fd443d70a3f5a6d2ec7c"
repository: "accelerator"
last_updated: "2026-12-30T09:08:45+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Build Cost Script Prices and Line Splitting Implementation Plan

## Overview

Make `build_cost.py` price each model by its exact ID at the current list price,
price cache writes by their recorded lifetime, and split a session on the newline
alone. Then recalculate the saved results, and stop old and new figures from
being compared.

## Current State Analysis

All paths below are under `.claude/skills/explore-pr/`.

- `scripts/build_cost.py` finds a price by looking for `opus`, `fable`, `sonnet`
  or `haiku` inside the model name (`PRICE_CLASS_OF`, `price_of`). Its three
  prices are out of date.
- `Turn` holds one `cache_write` count, priced at the five-minute rate.
- `entries_of` uses `splitlines()`. U+2028, U+2029 and U+0085, which JSON allows
  unescaped in a string, each cut a line in two, and the script stops with
  "line 1 is not JSON".
- `scripts/compare_passes.py` reads `dollars` from two saved reports in
  `pass_dollars`, and cannot tell which prices they used.
- `evals/baselines/build-cost/baseline.json` and `pr-258-rebuild.json` hold token
  counts for one model per agent, so their costs can be recalculated.

### Key Discoveries:

- In 210,377 usage records from this repository's sessions, the two lifetimes
  in `usage.cache_creation` are always present and always add up to
  `cache_creation_input_tokens`. None used fast mode, US-only inference or a
  web search.
- `claude-opus-5-5`, `claude-opus-5-6`, `claude-fable-5-2`, `claude-sonnet-5-5`
  and `claude-haiku-5-5` are the models in those records.
- At the new prices, with one-hour writes, the six passes of the #258 rebuild
  match `cliReportedDollars` in `pr-258-rebuild.json`, as do the two control
  passes.
- The skill's tests pass today (936), and `ruff` is clean.

## Desired End State

Every criterion of PP-1124 holds. A report states its price date, the saved
results agree with the script's prices, and a test fails if they ever stop
agreeing.

## What We're NOT Doing

- Adding prices for retired models, or the extra charges for fast mode, US-only
  inference and web searches.
- Fetching prices at run time.
- Changing `export_commits.py` or `export_trees.py`, which split bytes and do
  not have the fault.
- Editing merged plans, pull request descriptions or research documents.
- Running any build, eval or headless session.

## Implementation Approach

One phase and one pull request. Each step below is one red-green-refactor cycle
and one commit: write the tests, see them fail for the stated reason, then make
them pass. The recalculation comes after the script is right, because it uses
the script's own prices.

## Phase 1: Correct the prices and the splitting

### Changes Required:

#### 1. Split on the newline alone

**File**: `tests/test_build_cost.py`

Write one transcript line with `json.dumps(..., ensure_ascii=False)`, since the
default escapes the characters and hides the fault. Keep the separators as
escapes in the test. Red: all three cases raise `UnreadableTranscriptError`.

```python
@pytest.mark.parametrize("separator", ["\u2028", "\u2029", "\x85"])
def test_a_line_separator_inside_a_messages_text_does_not_split_its_line(
    cost, tmp_path, separator
):
    line = turn_line("2026-11-23T17:30:00Z", "m1", usage={"output": 40})
    line["message"]["content"] = [
        {"type": "text", "text": f"before{separator}after"}
    ]
    transcript = tmp_path / "session.jsonl"
    transcript.write_text(
        json.dumps(line, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    turns = cost.turns_in(transcript, cost.Window())

    assert [turn.output for turn in turns] == [40]
```

**File**: `scripts/build_cost.py`, in `entries_of`

```python
lines = transcript.read_text(encoding="utf-8").split("\n")
```

#### 2. Price each model by its exact ID and each cache write by its lifetime

**File**: `tests/test_build_cost.py`

- Give `turn_line` separate `cache_write_five_minutes` and
  `cache_write_one_hour` usage. It writes both under `cache_creation`, and
  their sum as `cache_creation_input_tokens`.
- Extend `test_usage_is_counted_once_per_api_message_however_many_lines_repeat_it`
  with 7 tokens under `ephemeral_5m_input_tokens` and 11 under
  `ephemeral_1h_input_tokens`, and assert the exact `Turn`. This pins which key
  feeds which lifetime.
- `Turn` gains a field, so update every positional `Turn(...)` in the tests.
- Replace `test_each_model_is_priced_by_its_class` with a table of every model
  ID in the work item and its five prices. For each ID, price a turn that has a
  million of one kind of token and none of the others, for each kind. Give
  `claude-haiku-5-5` its higher prices here, since a million-token prompt is
  over the limit, and price its output with an empty prompt at 0.50.
- `claude-haiku-5-5` at a context of exactly 100,000 tokens uses the lower
  prices, and at 100,001 the higher ones, output included. Make up the context
  from input, both kinds of cache write and cache reads.
- `Turn("claude-opus-5-5", 68, 0, 249_651, 4_870_216, 115_218).dollars()` is
  5.2759 to four decimal places.
- Extend `test_a_model_with_no_price_class_cannot_be_priced` to
  `claude-opus-5-60`, `claude-opus-9`, `claude-sonnet-4-5` and
  `anthropic.claude-opus-5-6`. One command-line test: exit code 2, the model
  named on stderr, nothing on stdout.
- A message with cache writes but no `cache_creation` stops the command line
  with exit code 2. So does one whose lifetimes do not add up to its cache
  writes. The message names the transcript and the API message, and gives the
  cache writes and the two lifetime counts. A message with no cache
  writes and no `cache_creation` is read normally.
- An agent's summary gives `cacheWriteFiveMinutes`, `cacheWriteOneHour` and
  their sum, `cacheWrite`.
- Update the dollar figures that
  `test_the_cost_per_thousand_changed_lines_is_dollars_over_thousands` expects:
  100,000 output tokens on Opus 5.5 are 2.00 USD, or 0.80 per 1,000 lines.

**File**: `scripts/build_cost.py`

Remove `PRICE_CLASS_OF`. The new parts:

```python
PRICES_READ_ON = "2026-12-30"
PRICES_SOURCE = "https://platform.claude.com/docs/en/about-claude/pricing"
LONG_PROMPT_TOKENS = 100_000


@dataclass(frozen=True, kw_only=True)
class Price:
    input: float
    cache_write_five_minutes: float
    cache_write_one_hour: float
    cache_read: float
    output: float


FABLE_5_2 = Price(
    input=8,
    cache_write_five_minutes=10,
    cache_write_one_hour=16,
    cache_read=0.20,
    output=40,
)
FABLE_5_1 = Price(
    input=10,
    cache_write_five_minutes=12.50,
    cache_write_one_hour=20,
    cache_read=0.25,
    output=50,
)
FABLE_5 = Price(
    input=10,
    cache_write_five_minutes=12.50,
    cache_write_one_hour=20,
    cache_read=1,
    output=50,
)
OPUS_5_5 = Price(
    input=4,
    cache_write_five_minutes=5,
    cache_write_one_hour=8,
    cache_read=0.20,
    output=20,
)
OPUS_5 = Price(
    input=5,
    cache_write_five_minutes=6.25,
    cache_write_one_hour=10,
    cache_read=0.50,
    output=25,
)
SONNET_5_5 = Price(
    input=2,
    cache_write_five_minutes=2.50,
    cache_write_one_hour=4,
    cache_read=0.10,
    output=10,
)
SONNET_5 = Price(
    input=2,
    cache_write_five_minutes=2.50,
    cache_write_one_hour=4,
    cache_read=0.20,
    output=10,
)
SONNET_4_6 = Price(
    input=3,
    cache_write_five_minutes=3.75,
    cache_write_one_hour=6,
    cache_read=0.30,
    output=15,
)
HAIKU_5_5 = Price(
    input=0.10,
    cache_write_five_minutes=0.125,
    cache_write_one_hour=0.20,
    cache_read=0.01,
    output=0.50,
)
HAIKU_5_5_LONG_PROMPT = Price(
    input=0.50,
    cache_write_five_minutes=0.625,
    cache_write_one_hour=1,
    cache_read=0.05,
    output=2.50,
)
HAIKU_4_5 = Price(
    input=1,
    cache_write_five_minutes=1.25,
    cache_write_one_hour=2,
    cache_read=0.10,
    output=5,
)

PRICES = {
    "claude-fable-5-2": FABLE_5_2,
    "claude-mythos-5-2": FABLE_5_2,
    "claude-fable-5-1": FABLE_5_1,
    "claude-mythos-5-1": FABLE_5_1,
    "claude-fable-5": FABLE_5,
    "claude-mythos-5": FABLE_5,
    "claude-opus-5-6": OPUS_5_5,
    "claude-opus-5-5": OPUS_5_5,
    "claude-opus-5": OPUS_5,
    "claude-opus-4-8": OPUS_5,
    "claude-opus-4-7": OPUS_5,
    "claude-opus-4-6": OPUS_5,
    "claude-opus-4-5": OPUS_5,
    "claude-opus-4-5-20251101": OPUS_5,
    "claude-sonnet-5-6": SONNET_5_5,
    "claude-sonnet-5-5": SONNET_5_5,
    "claude-sonnet-5": SONNET_5,
    "claude-sonnet-4-6": SONNET_4_6,
    "claude-haiku-5-5": HAIKU_5_5,
    "claude-haiku-4-5": HAIKU_4_5,
    "claude-haiku-4-5-20251001": HAIKU_4_5,
}
LONG_PROMPT_PRICES = {"claude-haiku-5-5": HAIKU_5_5_LONG_PROMPT}


def price_of(model: str, context: int) -> Price:
    if model not in PRICES:
        raise UnpricedModelError(model)
    if context > LONG_PROMPT_TOKENS:
        return LONG_PROMPT_PRICES.get(model, PRICES[model])
    return PRICES[model]
```

- `Turn` becomes `model, input, cache_write_five_minutes,
  cache_write_one_hour, cache_read, output`, with `cache_write` as a property
  that adds the two. `dollars` passes `self.context` to `price_of`. `merged`
  takes the larger of each field, as now. `turn_of` and `merged` pass the counts
  by keyword.
- `turns_in`, which knows the transcript, raises
  `UnknownCacheLifetimeError(ValueError)` when a message's two lifetimes do not
  add up to its `cache_creation_input_tokens`. A missing `cache_creation` counts
  as zero for both, so one check covers both cases. `main` handles it beside
  `UnpricedModelError`.
- `UnpricedModelError` says "no list price for model …; add it to PRICES from"
  and the source.
- `usage_totals` adds the two new keys and keeps `cacheWrite`.
- Correct the module docstring, which says every cache write is priced at the
  five-minute rate.

#### 3. Say which prices a report uses, and what it leaves out

**File**: `tests/test_build_cost.py`

- The JSON report has `"prices": {"readOn": …, "source": …}` with the script's
  two constants, and the Markdown report contains both.
- `--help` names fast mode, US-only inference and web searches as not counted.
  Run it with a wide `COLUMNS`, because `argparse` wraps the text to the
  terminal.

**File**: `scripts/build_cost.py`

`report` adds `prices`, `CAPTION` gives the date and source, and the argument
parser gets an `epilog` about the charges left out. The module docstring says
the same.

#### 4. Refuse to compare reports at different prices

**File**: `tests/test_compare_passes.py`

- The `cost_report` helper takes a `read_on` date, with one default for both
  sides, so the existing tests show that equal dates still compare.
- Different dates, one missing date, and two missing dates each stop
  `compare.main` with status 2. Stderr gives each side's date, or says it has
  none, and says to run `build_cost.py` again. Nothing goes to stdout.
- A refused comparison that also has `--sample` writes no sample.

**File**: `scripts/compare_passes.py`

```python
class IncomparablePricesError(ValueError):
    def __init__(self, dates: dict[str, str | None]) -> None:
        described = "; ".join(
            f"the {side}'s prices were read on {date}"
            if date
            else f"the {side}'s report has no price date"
            for side, date in dates.items()
        )
        super().__init__(
            f"cannot compare costs at different prices: {described}. "
            "Run build_cost.py again for the older report"
        )


def price_date(cost: dict) -> str | None:
    return cost.get("prices", {}).get("readOn")


def require_the_same_prices(treatment: dict, control: dict) -> None:
    dates = {TREATMENT: price_date(treatment), CONTROL: price_date(control)}
    if None in dates.values() or len(set(dates.values())) > 1:
        raise IncomparablePricesError(dates)
```

`measured` reads the two reports and calls this before any other work, then
passes the loaded reports to `pass_dollars`. `main` prints the error to stderr
with the `compare_passes.py:` prefix and returns 2. The module docstring says
that both `--cost` reports must have the same price date.

#### 5. Recalculate the saved results

**File**: `tests/test_build_cost.py`

Read both saved files. Their reports are the four in `builds`, and the
`treatment` and `control` of the rebuild. For each report:

- `prices.readOn` equals the script's `PRICES_READ_ON`;
- each agent with turns costs what a `Turn` of its saved tokens costs;
- each role's and the total's dollars are the sum of their agents';
- `dollarsPerThousandLines` agrees with the dollars and changed lines, by the
  same rule as `role_tally`;
- main sessions in `baseline.json` have only one-hour writes and subagents only
  five-minute writes, and every pass of the rebuild has only one-hour writes.

Assert the build totals too, to the cent:

| Report | Before | After |
| --- | --- | --- |
| 258-1 | 151.73 | 53.69 |
| 250-1 | 162.65 | 29.09 |
| 250-2 | 153.98 | 51.93 |
| 264-2 | 187.49 | 63.02 |
| #258 rebuild, treatment | 106.01 | 29.39 |
| #258 rebuild, control | 22.36 | 5.83 |

**Files**: `evals/baselines/build-cost/baseline.json`,
`evals/baselines/build-cost/pr-258-rebuild.json`

Rewrite the reports with a short script in the scratch folder, not committed. It
imports `build_cost.py`, adds the two lifetime counts and `prices`, and
recalculates the dollars. It changes no token count, turn count or line count.
Write with `json.dumps(…, indent=1)` and a final newline, which reproduces both
files byte for byte today, so the diff shows only real changes.

Then correct what `pr-258-rebuild.json` derives from those dollars:

| Field | Before | After |
| --- | --- | --- |
| `goals…DollarsPerThousandLines` `baseline`, `rebuild`, `target` | 5.58, 4.24, 2.79, as run | 1.12, 1.25, 0.56, at Opus 5.5's prices |
| the same goal's `asRun` `baseline`, `rebuild`, `reduction` | 5.58, 4.24, 0.24 | 1.88, 1.23, 0.35 |
| `goals.followUp` | $28 of $73 | $7.58 of $18.43 |
| `readingPassesAgainstBaseline` pass a dollars | 42.85, 20.63 | 15.25, 5.28 |
| pass b dollars | 34.04, 32.30 | 11.06, 7.98 |
| pass c dollars | 29.21, 20.17 | 9.48, 5.18 |
| `comparison` pass dollars, treatment and control | 3.49, 22.36 | 2.34, 5.83 |
| `passDollars.below`, `pass dollars below the control` and the verdict's value for it | 0.844 | 0.598 |
| `holds` for that criterion | true | false |
| `buildTotal.dollars`, `withControl` | 106.01, 136.36 | 29.39, 37.61 |
| `controlRefused.dollars` | 7.99 | 2.39 |

- In `comparison.criteria`, move the pass-dollars entry from `held` to `failed`,
  as "59.8% lower against at least 60%".
- `comparison.decision` keeps its outcome, and says that pin agreement and pass
  dollars both fail.
- `method` gives the price date, and says that every pass wrote to the one-hour
  cache.
- `cliReportedDollars` and its note do not change: they are Claude Code's own
  figures.
- `controlRefused` has no saved tokens today. Add them, so that it can be
  recalculated like the rest: `claude-opus-5-5`, 24 input, 0 five-minute and
  165,994 one-hour cache writes, 1,208,640 cache reads and 40,905 output. They were read
  from its session, `3f1e94ba`, on 2026-12-30.

Assert in the same test file that these derived figures agree with the reports,
at their saved rounding:

- `passDollars`, and the two other copies of `below`, with what
  `compare_passes.pass_dollars` returns for the saved treatment and control, and
  `holds` with the criterion's own answer;
- the goal's judged and as-run figures, and the dollars in
  `readingPassesAgainstBaseline`, with 258-1 and the treatment;
- `buildTotal.dollars` with the treatment's total, and `withControl` with that
  plus the control's total and `controlRefused.dollars`, which is what a `Turn`
  of its saved tokens costs;
- each reading, tests and control pass's dollars with its `cliReportedDollars`,
  to a hundredth of a cent. This is the one check of the Opus 5.5 and Sonnet 5.5
  prices that does not depend on the pricing page.

#### 6. Correct the figures in the documents

**File**: `evals/baselines/build-cost/README.md`

- Totals become 53.69, 29.09, 51.93 and 63.02 USD. Reading costs per 1,000 lines
  become 1.88, 3.81 and 4.60 (A and B only) USD, and unknown for 264-2.
- The target is still 50% less than 258-1. The user decided on 2026-12-30 to
  judge it on both builds' tokens at one model's prices, the model of the judged
  build's reading passes, with every cache write at the five-minute rate. At
  Opus 5.5 prices that is at most 0.56 USD against 1.12 USD, and the rebuild
  misses it at 1.25 USD. What the builds cost as they ran, 1.23 USD against
  1.88 USD, is reported and not judged. A new baseline is a paid run: it is
  considered only when a change comes close to the target, and needs the user's
  approval.
- Say that costs are at the list prices read on 2026-12-30, that a test keeps
  them in step with the script, and that a price change means recalculating
  both files in the same commit. Explain how: price each agent's saved tokens
  with the script's `Turn`, then add up the roles and totals, then correct what
  `pr-258-rebuild.json` derives from them. The tests check its numbers. The
  sentences in `goals.followUp`, `comparison.criteria`, `comparison.decision` and
  `method` have to be corrected by hand.
- Say that the test against `cliReportedDollars` holds only at the prices of
  2026-12-30. The first change to the Opus 5.5 or Sonnet 5.5 price retires that
  test; Claude Code's own figures are never altered.
- `baseline.json` no longer holds the script's output as it was printed. Say that
  its tokens are as printed, and its costs recalculated from them.
- Say that the lifetimes of 258-1 and 250-2 are inferred from 250-1 and 264-2,
  because their sessions are gone, and could make each total up to about 9 USD
  too low.
- Say that the rebuild's passes wrote to the dearer one-hour cache and 258-1's
  to the five-minute one. The rebuild is 35% cheaper per 1,000 lines as it ran,
  and would be 45% cheaper with the same cache. The target is missed either
  way. Say too that neither figure measures the briefs: 258-1's reading passes
  ran on Fable 5.2, the rebuild's on Opus 5.5 and its tests passes on Sonnet
  5.5. At one model's prices and with the same cache, the rebuild's tokens cost
  11% (Opus 5.5) to 16% (Fable 5.2) more.
- Say that fast mode, US-only inference and web searches are not counted.
- Remove the statements that Fable is priced as Opus and that the totals round
  to the cost report's. Say instead that documents written before this date
  quote build totals about three to six times as high, and Sonnet passes about
  1.5 times as high.

**Files**: `reference/streaming.md`, `reference/asking.md`

These estimates came from a cost report whose data is not in the repository, so
they cannot be recalculated. Keep each and mark it: "as `build_cost.py` counted
it until December 2026, when it put whole builds at about three to six times
their cost at today's prices". Reword the sentences so that they still read
well.

### Success Criteria:

#### Automated Verification:

- [x] Each new test was seen to fail before its change
- [x] The skill's tests pass:
  `uv run pytest .claude/skills/explore-pr/tests`
- [x] No name-matching is left:
  `grep -n PRICE_CLASS .claude/skills/explore-pr/scripts/build_cost.py` finds
  nothing
- [x] Every dollar amount in the documents is recalculated or marked:
  `grep -rnE '\$[0-9]' .claude/skills/explore-pr/reference .claude/skills/explore-pr/evals/baselines/build-cost/README.md`
  finds only recalculated figures in the README, and only marked passages in
  `streaming.md` and `asking.md`. Read the sentence around each match
- [x] `mise run fix && mise run check` passes
- [x] `mise run` passes, as the last step

#### Manual Verification:

- [x] If the session `20281f18` is still under `~/.claude/projects`, running the
  script on it gives a total of $5.28, as Claude Code reported. This only reads
  the file

---

## Testing Strategy

The tests listed in each step are the whole of it. The strongest checks are
independent of the script: Claude Code's own figures for eight passes, and the
expected build totals.

## Migration Notes

Cost reports saved outside the repository have no price date, so
`compare_passes.py` refuses them until they are produced again. Any spending
limit stated "by `build_cost.py`" before this change means less after it, by an
amount that depends on the model. In the saved builds, Fable 5.2 costs came down
by 2.8 to 3.0 times, Opus 5.5 costs by 3.8 to 5.6 times, and Sonnet 5.5 passes
by about 1.5 times.

## References

- Work item:
  `meta/work/PP-1124-wrong-prices-and-line-splitting-in-the-explore-pr-build.md`
- Prices: https://platform.claude.com/docs/en/about-claude/pricing (read
  2026-12-30)
- Earlier plan: `meta/plans/2026-12-05-explore-pr-review-pace.md`, phase 5

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Price a model by its exact ID, and stop on any other

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - match a part of the name, as before
  - fall back to the nearest family's price with a warning
- **Why**: models of one family have different list prices, so a guessed price
  is wrong without a word.
- **Cost**: each new model stops the script until its price is added.
- **Enforced at**: `.claude/skills/explore-pr/scripts/build_cost.py` — `if model not in PRICES:`
- **Pinned by**: `.claude/skills/explore-pr/tests/test_build_cost.py::test_a_model_with_no_list_price_cannot_be_priced`

### D2: Stop when a message's cache writes have no recorded lifetime

- **Decided in**: plan
- **Status**: active
- **Alternatives**: price the unexplained writes at the five-minute rate
- **Why**: the one-hour rate is 1.6 times the five-minute one, so an assumed
  lifetime can be badly wrong.
- **Cost**: a transcript in an older format, without lifetimes, cannot be costed.
- **Enforced at**: `.claude/skills/explore-pr/scripts/build_cost.py` — `if turn.cache_write != cache_writes:`
- **Pinned by**: `.claude/skills/explore-pr/tests/test_build_cost.py::test_cache_writes_of_unknown_lifetime_are_named_and_the_script_exits_2`

### D3: Compare two cost reports only when their price dates are equal

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - compare the prices themselves
  - warn and compare anyway
- **Why**: a ratio of costs at different prices measures the prices as well as
  the passes, and one date stands for the whole set of prices.
- **Cost**: a report saved without a date must be produced again, even if its
  prices happen to match.
- **Enforced at**: `.claude/skills/explore-pr/scripts/compare_passes.py` — `if None in dates.values() or len(set(dates.values())) > 1:`
- **Pinned by**: `.claude/skills/explore-pr/tests/test_compare_passes.py::test_costs_at_different_or_undated_prices_are_refused_before_any_work`

### D4: Keep the saved results at the script's current prices

- **Decided in**: plan
- **Status**: active
- **Alternatives**: leave the saved costs as printed, marked as old prices
- **Why**: later builds are judged against these costs, and only costs at the
  same prices can be compared.
- **Cost**: a price change means recalculating both files in the same commit,
  and retires the test against Claude Code's own figures.
- **Enforced at**: `.claude/skills/explore-pr/tests/test_build_cost.py` — `def test_a_saved_report_is_at_the_scripts_prices(cost, saved):`
- **Pinned by**: `.claude/skills/explore-pr/tests/test_build_cost.py::test_each_saved_agent_costs_what_its_saved_tokens_cost`

### D5: Infer the cache lifetimes of the two builds whose sessions are gone

- **Decided in**: plan
- **Status**: active
- **Alternatives**: leave 258-1 and 250-2 without costs
- **Why**: 250-1 and 264-2 both wrote to the one-hour cache in the main session
  alone, and 258-1 is the build that the targets are set against.
- **Cost**: if the pattern did not hold, each total is up to about 9 USD too
  low.
- **Enforced at**: `.claude/skills/explore-pr/tests/test_build_cost.py` — `def test_past_builds_cached_for_an_hour_in_the_main_session_alone(build):`
- **Pinned by**: `.claude/skills/explore-pr/tests/test_build_cost.py::test_past_builds_cached_for_an_hour_in_the_main_session_alone`
