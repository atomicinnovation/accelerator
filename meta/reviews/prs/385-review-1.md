---
type: "pr-review"
id: "385-review-1"
title: "[PP-1124] Price explore-pr's builds by exact model and cache lifetime"
date: "2026-12-30T09:34:47+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:385"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "documentation", "security"]
review_number: 1
pr_number: 385
tags: ["explore-pr", "build-cost"]
last_updated: "2026-12-30T09:34:47+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #385 - [PP-1124] Price explore-pr's builds by exact model and cache lifetime

**Verdict:** COMMENT

The repair does what it says. All 21 model IDs carry the prices on the pricing page, read again for this review, and Haiku 5.5's 100,000-token limit counts the tokens that page says it counts. A separate calculation gives the same cost for every saved agent. The one major finding is about what the recalculated figures are said to mean: the rebuild's saving, and the target, now mix the price of the model with the effect of the briefs. No finding changes a saved cost.

Severity: 0 critical, 1 major, 13 minor, 3 suggestions.

### Cross-Cutting Themes

- **The price date is a convention, not a guard** (flagged by: architecture, code quality, correctness, documentation, test coverage): `compare_passes.py` relies on the date alone, and nothing says when it must change.
- **Saved totals can be repriced only for simple agents** (flagged by: architecture, correctness): the README's method and its test do not work for Haiku 5.5 or for an agent with two models.

### Strengths

- ✅ Models are matched by exact ID, so `claude-opus-5-60` and `anthropic.claude-opus-5-6` stop the script and are named.
- ✅ One comparison catches both missing cache lifetimes and lifetimes that do not add up, on every line and before repeated lines are merged.
- ✅ U+2028, U+2029 and U+0085 inside a message no longer split its line, and a test proves each one.
- ✅ Different or missing price dates are refused before any other work, so no partial sample is left behind.
- ✅ The saved costs are tied to the script's prices and to Claude Code's own reported figures.
- ✅ The changed result, 59.8% instead of 84.4%, is stated openly in the README, the saved results and the work item.
- ✅ No private session content was found. The diff adds token counts, dollars, short session IDs and synthetic test data.

### General Findings

- None.

### Additional Findings

- 🔵 `.claude/skills/explore-pr/tests/test_build_cost.py:656-674`: The saved comparison's overall `verdict.holds` is not checked. Changing it to `true` leaves every test passing (Test Coverage)
- 🔵 `.claude/skills/explore-pr/tests/test_build_cost.py:605-614`: `assert_adds_up` leaves out `input`, `cacheRead`, `output` and `turns`, so a wrong role or total count passes (Test Coverage)
- 🔵 `.claude/skills/explore-pr/evals/baselines/build-cost/README.md:42-54`: Steps 1 to 3 are pure arithmetic, but no committed script does them (Code Quality)
- 🔵 `.claude/skills/explore-pr/tests/test_build_cost.py:180`: The Haiku 5.5 row mixes the long-prompt input rates with the standard output rate. It is right for the test, but matches no row of the pricing page (Code Quality)
- 🔵 `.claude/skills/explore-pr/tests/test_build_cost.py:669-671`: No test gives `require_the_same_prices` a report in `build_cost.py`'s real shape (Test Coverage)
- 🔵 `.claude/skills/explore-pr/tests/test_build_cost.py:515-524`: The Markdown caption's note on charges not counted is not tested (Test Coverage)
- 🔵 `.claude/skills/explore-pr/reference/streaming.md:95-97`: "Today's prices" has no date, here and in `asking.md`, so it will go stale (Documentation)

### What was checked

- `uv run pytest .claude/skills/explore-pr/tests`: 1100 passed. No CI lane runs these tests.
- `turns_in` read 4,000 real session files from this repository's projects, and every turn had a price. The mutations named in the comments were run in a scratch copy.

## Inline Comments

### `.claude/skills/explore-pr/evals/baselines/build-cost/README.md:96-99` — The rebuild's 35% saving comes from cheaper models, not from the new briefs
**Severity**: major | **Confidence**: high | **Lens**: Documentation, Correctness

This paragraph gives the cache as the only difference from 258-1. The models differ too. 258-1's reading passes ran on `claude-fable-5-2`. The rebuild's ran on `claude-opus-5-5`, at half the input and output price, and its tests passes ran on `claude-sonnet-5-5`. The old script priced Fable as Opus, so the old 24% did not mix those two in. Exact prices do.

I recalculated the saved tokens, all with five-minute cache writes, per 1,000 changed lines:

| Tokens of | Fable 5.2 | Opus 5.5 |
| --- | --- | --- |
| 258-1's reading passes | $1.88 | $1.12 |
| the rebuild's reading and tests passes | $2.19 | $1.25 |

At one model's prices, the rebuild costs 11–16% **more**, not 35–45% less.

**Impact**: The target is there to judge "a change to how passes are briefed". 258-1's own tokens, moved to Opus 5.5, already cost 40% less, with no change to the briefs. So a later change can come close to the $0.94 target, or pass it, because of the model alone. `goals` in `pr-258-rebuild.json` has the same fault.

**Suggestion**: Name the models here and in a new column of the table at the top (250-1 also ran on Opus 5.5, the other three on Fable 5.2). Give the same-model figure beside the same-cache one. Say in "Targets" that a build is compared with 258-1 at one model's prices. These figures reprice the same tokens, so they are a guide: another model would use a different number of tokens.

---

### `.claude/skills/explore-pr/scripts/build_cost.py:28` — Nothing says when the price date must change
**Severity**: minor | **Confidence**: high | **Lens**: Architecture, Code Quality, Correctness, Documentation, Test Coverage

`compare_passes.py` takes an equal `PRICES_READ_ON` as proof of equal prices, but nothing ties the date to the prices. The README's steps under "When a price changes" do not mention it, and the unknown-model message says only to add the model to `PRICES`.

**Failure case**: Someone changes a price, updates the test's table and recalculates the saved files, but leaves the date. Every test passes. A report saved before the change is then compared with one made after it, which is what this PR sets out to refuse.

**Suggestion**: Make "set `PRICES_READ_ON`" the first step in the README. Say there whether adding a model moves the date: if it does, all six saved reports need the new date, although no cost changed. For a firmer guard, put a short digest of the prices in the report and compare that too.

---

### `.claude/skills/explore-pr/evals/baselines/build-cost/README.md:45-46` — Summed tokens cannot be priced as one `Turn` for Haiku 5.5 or for two models
**Severity**: minor | **Confidence**: high | **Lens**: Architecture, Correctness

This step prices an agent's total tokens as one `Turn`. That is right for today's saved agents, but not for every report the script can make.

**Failure case**: A Haiku 5.5 agent has three turns of 50,000 cache-read tokens. The script prices each at the lower rate, $0.0015 in all. As one `Turn` the context is 150,000, so it costs $0.0075. An agent that used two models is saved as `"model-a, model-b"`, which has no price. `test_each_saved_agent_costs_what_its_saved_tokens_cost` works the same way, so it would reject a correct report.

**Suggestion**: Say that the step holds only for an agent with one model and one price for all its turns.

---

### `.claude/skills/explore-pr/scripts/compare_passes.py:407` — A pass missing from the treatment's report counts as a saving
**Severity**: minor | **Confidence**: high | **Lens**: Correctness

The new check refuses different price dates, but `pass_dollars` still accepts reports that cover different passes. It takes the passes from the control, and a pass the treatment lacks adds $0.

**Failure case**: Remove tests pass b from the treatment in `pr-258-rebuild.json`. The saving becomes 82.5% instead of 59.8%, and the 60% criterion holds.

This was so before the PR, but it is the same kind of invalid comparison.

**Suggestion**: Stop with exit code 2 and name the missing pass, here or in a follow-up.

---

### `.claude/skills/explore-pr/scripts/build_cost.py:302-304` — A transcript that is not valid UTF-8 ends in a traceback
**Severity**: minor | **Confidence**: high | **Lens**: Correctness

The read now names UTF-8, but only `OSError` is caught. `UnicodeDecodeError` is a `ValueError`, and `main` does not catch it.

**Failure case**: A transcript that holds the byte `0xFF`, or is cut off inside a multi-byte character, exits with code 1 and a traceback that does not name the file. Every other unreadable transcript exits with code 2 and names it. No wrong cost is reported.

**Suggestion**: Catch `UnicodeDecodeError` too, and raise `UnreadableTranscriptError(transcript, "it is not valid UTF-8")`.

---

### `.claude/skills/explore-pr/scripts/build_cost.py:180-182` — No test covers the skip for synthetic messages
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

`price_of` stops the script for any model without a price. `turns_in` keeps `<synthetic>` messages away from it, but no test holds one. With that condition removed, every test still passes.

**Impact**: Losing the condition would stop the script on any session that holds a synthetic message with a usage block. The condition is older than this PR.

**Suggestion**: Add a test with one real and one `<synthetic>` message that expects only the real turn.

---

### `.claude/skills/explore-pr/tests/test_build_cost.py:116-131` — Adding up repeated cache writes would still pass this test
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

Message `m1` has no cache writes on its first line, and 7 and 11 on its second. If `Turn.merged` added the lines' cache writes instead of taking the larger, the result would be the same. I made that change for the one-hour writes, and every test still passed.

**Impact**: Counting a message's cache writes once per line is the overcharge this test is named for.

**Suggestion**: Give both lines the same non-zero cache writes.

---

### `.claude/skills/explore-pr/tests/test_build_cost.py:478-487` — Lifetimes that exceed the cache-write total are not tested
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

Both cases record fewer lifetime tokens (0 and 11) than the message's 18 cache writes. With `!=` changed to `<` in `turns_in`, every test still passes.

**Impact**: A message whose lifetimes add up to more than its total could come to be priced, although the script promises to stop.

**Suggestion**: Add a case such as 7 five-minute and 18 one-hour tokens.

---

### `.claude/skills/explore-pr/evals/baselines/build-cost/README.md:29-32` — The inferred cache lifetimes also affect the target
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

This note says the totals of 258-1 and 250-2 could be about $9 too low. The $1.88 baseline and the $0.94 target rest on the same inference, and nothing says so.

**Impact**: If 258-1's reading passes wrote to the one-hour cache, they cost $2.30 per 1,000 lines, and the target would be $1.15.

**Suggestion**: Add one sentence here or under "Targets".

---

### `meta/prs/385-description.md:75` — "About a third" is wrong for Opus 5.5 and Sonnet
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

An old limit means about a third of its amount only for the Fable 5.2 builds (2.8 to 3.0 times). The saved Opus 5.5 builds fall by 3.6 to 5.6 times, and the Sonnet passes by about 1.5 times. The README in this PR says "about three to six times".

**Impact**: Someone who divides an old Opus limit by three sets it too high.

**Suggestion**: Give the range by model, here and in the plan's Migration Notes.

---

## Per-Lens Results

### Architecture

**Summary**: The structure is sound for a small local script. Two small gaps: when the date must change, and which agents can be repriced.

**Comments**:

- 🔵 `.claude/skills/explore-pr/scripts/build_cost.py:28`: Nothing says when the price date must change (minor)
- 🔵 `.claude/skills/explore-pr/evals/baselines/build-cost/README.md:45`: Summed tokens cannot be priced as one `Turn` for Haiku 5.5 or for two models (minor)

### Code Quality

**Summary**: The repair is simple and in proportion to the fault. The open points are about what the next person must do when a price or model changes.

**Comments**:

- 🔵 `.claude/skills/explore-pr/scripts/build_cost.py:28`: Nothing says when the price date must change (minor)
- 🔵 `.claude/skills/explore-pr/evals/baselines/build-cost/README.md:42-54`: Steps 1 to 3 are pure arithmetic, but no committed script does them (minor)
- 🔵 `.claude/skills/explore-pr/tests/test_build_cost.py:180`: The Haiku 5.5 row mixes the long-prompt input rates with the standard output rate. It is right for the test, but matches no row of the pricing page (minor)

### Test Coverage

**Summary**: Coverage of the changed behaviour is strong. A few mutations leave every test passing. The lens rated the synthetic-message gap major. It is recorded as minor, because the skip and the stop for unknown models are both older than this PR.

**Comments**:

- 🔵 `.claude/skills/explore-pr/scripts/build_cost.py:28`: Nothing says when the price date must change (minor)
- 🔵 `.claude/skills/explore-pr/scripts/build_cost.py:180`: No test covers the skip for synthetic messages (minor)
- 🔵 `.claude/skills/explore-pr/tests/test_build_cost.py:116`: Adding up repeated cache writes would still pass this test (minor)
- 🔵 `.claude/skills/explore-pr/tests/test_build_cost.py:478`: Lifetimes that exceed the cache-write total are not tested (minor)
- 🔵 `.claude/skills/explore-pr/tests/test_build_cost.py:656-674`: The saved comparison's overall `verdict.holds` is not checked. Changing it to `true` leaves every test passing (minor)
- 🔵 `.claude/skills/explore-pr/tests/test_build_cost.py:605-614`: `assert_adds_up` leaves out `input`, `cacheRead`, `output` and `turns`, so a wrong role or total count passes (minor)
- 🔵 `.claude/skills/explore-pr/tests/test_build_cost.py:669-671`: No test gives `require_the_same_prices` a report in `build_cost.py`'s real shape (suggestion)
- 🔵 `.claude/skills/explore-pr/tests/test_build_cost.py:515-524`: The Markdown caption's note on charges not counted is not tested (suggestion)

### Correctness

**Summary**: The pricing logic is sound: lookup, cache lifetimes, the Haiku limit and line splitting all do what the PR says. The gaps found do not change a saved figure.

**Comments**:

- 🟡 `.claude/skills/explore-pr/evals/baselines/build-cost/README.md:96`: The rebuild's 35% saving comes from cheaper models, not from the new briefs (major)
- 🔵 `.claude/skills/explore-pr/scripts/build_cost.py:28`: Nothing says when the price date must change (minor)
- 🔵 `.claude/skills/explore-pr/evals/baselines/build-cost/README.md:45`: Summed tokens cannot be priced as one `Turn` for Haiku 5.5 or for two models (minor)
- 🔵 `.claude/skills/explore-pr/scripts/compare_passes.py:407`: A pass missing from the treatment's report counts as a saving (minor)
- 🔵 `.claude/skills/explore-pr/scripts/build_cost.py:302`: A transcript that is not valid UTF-8 ends in a traceback (minor)

### Documentation

**Summary**: The figures in the README follow from the saved tokens. The main fault is that the rebuild's saving is explained by the cache alone.

**Comments**:

- 🟡 `.claude/skills/explore-pr/evals/baselines/build-cost/README.md:96`: The rebuild's 35% saving comes from cheaper models, not from the new briefs (major)
- 🔵 `.claude/skills/explore-pr/scripts/build_cost.py:28`: Nothing says when the price date must change (minor)
- 🔵 `.claude/skills/explore-pr/evals/baselines/build-cost/README.md:29`: The inferred cache lifetimes also affect the target (minor)
- 🔵 `meta/prs/385-description.md:75`: "About a third" is wrong for Opus 5.5 and Sonnet (minor)
- 🔵 `.claude/skills/explore-pr/reference/streaming.md:95-97`: "Today's prices" has no date, here and in `asking.md`, so it will go stale (suggestion)

### Security

**Summary**: No prompts, message text, file contents, absolute home paths, email addresses or credentials in the added lines. The new error messages carry only paths, IDs, model names, counts and dates. No findings.

**Comments**:

- None.
