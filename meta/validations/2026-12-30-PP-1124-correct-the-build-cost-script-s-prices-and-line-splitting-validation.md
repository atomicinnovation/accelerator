---
type: "plan-validation"
id: "2026-12-30-PP-1124-correct-the-build-cost-script-s-prices-and-line-splitting-validation"
title: "Validation Report: Build Cost Script Prices and Line Splitting Implementation Plan"
date: "2026-12-30T09:08:45+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-30-PP-1124-correct-the-build-cost-script-s-prices-and-line-splitting"
tags: ["explore-pr", "skills", "build-cost"]
last_updated: "2026-12-30T09:08:45+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Build Cost Script Prices and Line Splitting

### Implementation Status

✓ Phase 1: Correct the prices and the splitting - Fully implemented

### Automated Verification Results

Run after the rebase onto `main` at `5d8825a9`, unless stated:

✓ `uv run pytest .claude/skills/explore-pr/tests`: 1100 passed
✓ `mise run fix && mise run check` exited 0, and `fix` changed no file
✓ `grep -n PRICE_CLASS` on `build_cost.py` finds nothing
✓ Every dollar amount in the README is recalculated, and the only ones in
`reference/`, in `streaming.md` and `asking.md`, are marked as the old count
✓ With the old scripts and saved results from `main`, the new tests fail: 168
of the 208 in the two test files. The three line-separator tests fail with
"line 1 is not JSON", as the plan says
✓ Every Decision Log anchor (D1–D5) appears on exactly one line of its file,
and every pinning test exists

The bare `mise run` was not repeated. The builder reported that it exited 0
before the rebase, on the last code commit. The rebase brought in changes to
`tasks/`, `cli/` and the version files, and none to explore-pr.

### Code Review Findings

#### Matches Plan:

- All 21 model IDs carry the prices on the pricing page, which was read again
  for this validation. The page also confirms that Haiku 5.5's 100,000-token
  limit counts cache reads and writes.
- A separate calculation, which does not import `build_cost.py`, gives the
  same cost for every saved agent. The totals are 53.69, 29.09, 51.93, 63.02,
  29.39 and 5.83 USD.
- Raising the Opus 5.5 output price by one dollar in a copy makes 8 tests fail,
  so the saved results cannot fall behind a price change.
- The claims in the README hold: up to about 9 USD too low for 258-1 and 250-2,
  35% cheaper as run, and 45% cheaper with the same cache.
- The script gives 5.2759 USD for session `20281f18`, as Claude Code reported.

#### Deviations from Plan:

- The README now says that the Sonnet tests passes cost 59.8% less than the
  Opus control, which misses the 60% criterion, and that they stay on Opus. The
  plan put this only in `pr-258-rebuild.json` and the work item. This
  validation found the gap and closed it.

#### Potential Issues:

- Two old estimates stay in `streaming.md` and `asking.md`, marked as the old
  count. Their source data is not in the repository, so they cannot be
  recalculated.
- The cache lifetimes of 258-1 and 250-2 are inferred. The README says so.
- Merged plans and pull request descriptions still give the old figures,
  including the 84% saving. The work item leaves them out of scope, and the
  README warns about them.

### Manual Testing Required:

None. The plan's one manual check, session `20281f18`, was run again here.

### Recommendations:

- When a price changes, follow "When a price changes" in the README in the same
  commit.
