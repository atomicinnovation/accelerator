---
type: "pr-review"
id: "375-review-1"
title: "[PP-1107] Start every design-automation unit suite at once and split the slow ones"
date: "2026-12-30T00:05:00+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:375"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "performance"]
review_number: 1
pr_number: 375
tags: ["build-system", "design-automation", "performance", "tests"]
last_updated: "2026-12-30T00:05:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #375 - [PP-1107] Start every design-automation unit suite at once and split the slow ones

**Verdict:** COMMENT

The PR is well structured across all six lenses. Each split moves its cases into a file of its own unchanged, the shared fixtures have small, intent-named interfaces, the lane takes its concurrency from the suites it discovers, and the three shortened cases still fail when the behaviour they pin breaks. The main open concern is the CPU headroom of the larger start-up burst on 3–4 CPU runners. The burst was sized with the lane running alone, while in CI it shares the job with the CPU-bound unit lanes, and concurrency grows with every new suite file. Nothing is critical: the PR's own CI runs are already the stated evidence for the burst (D21).

### Cross-Cutting Themes

- **Start-up burst headroom** (flagged by: performance, architecture, correctness, test-coverage). The burst figures assume the runner's CPUs are the lane's alone. Concurrency equals the suite count with no ceiling. The pair case now tells a slow launch from a contended fast one by exactly the allowance, so it is the case most likely to fail spuriously if contention is worse than sized. Read the CI runs with this in mind before merging.
- **Copied fixture constants** (flagged by: architecture, code-quality). The protocol commands are defined in two fixtures. The warm-up token and supervision options are in two files. The forked-daemon fixture keeps names from the suite it came from.

### Tradeoff Analysis

- **Wall time vs contention safety**: running every file at once makes the lane only as slow as its slowest suite, but it puts the whole burst in the first second. A cap just above the number of slow suites would keep almost all of the saving while bounding the burst. This is the user's design call, already recorded as a risk to watch (D3).

### Strengths

- ✅ Suites are split by file, not by nesting describes, so moved cases share no process state, including `supervised-daemon`'s `unhandledRejection` listener.
- ✅ The fixtures keep their transport and setup private (`forkedDaemon`, `onARunner`) and export domain-named helpers (`withDaemon`, `onARunnerThatPaysOnlyItsLoad`, `supervisionAgainstTheFakeBrowser`).
- ✅ `--test-concurrency` comes from the discovered suite list, and the suite floor is pinned to the tree, so a lost split file stops the lane.
- ✅ The shortened cases keep their mutation sensitivity: pinning `FAKE_PLAYWRIGHT_IMPORT_MS` to 0 makes a swapped load/launch fail by about 950 ms, and the pair case's once-across-processes marker still separates 0, 1 and 2 slow launches.
- ✅ The timing chain is unchanged (7000 / 12000 / 18000 / 35000 ms), so no margin, allowance or real-timing bound moves.
- ✅ The PR is measurement-led throughout, and Phase 5 is honestly reported as saving no wall time.

### General Findings

- 🔵 **Performance**: the lane is off the `test-unit` job's critical path (`test:unit:tasks`), so compare the whole job's duration too, to confirm the burst does not lengthen it.
- 🔵 **Performance**: peak memory of about 61 daemons plus 21 runners on the 7 GB macOS runner is unmeasured. Consider recording summed RSS with the burst figures.
- 🔵 **Architecture**: the suite floor is enforced as "at least N" in the lane and pinned as "equal to the tree" by a test (D4, D5). This is deliberate, noted for awareness.
- 🔵 **Test Coverage**: only the manual sorted-name comparison shows that a split kept every case, because a dropped-plus-duplicated case would keep both counts. Optionally, reject duplicate full case names in the lane.

### Additional Findings

- 🔵 `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/supervised-daemons.js:3` — the fixture's name differs by one letter from the production module `supervised-daemon.js` (Standards)


## Inline Comments

### `tasks/README.md:2893-2897` — Burst sizing ignores the CPU-bound lanes running in parallel in the same test-unit job
**Severity**: major | **Confidence**: medium | **Lens**: Performance

🟡 **Performance**

The README says starting every suite at once is safe on 3–4 CPU runners "because the suites mostly sleep". The plan sized the burst with the lane running alone on a 16-core Mac: 61 daemons × 0.07 CPU-s, divided over 4 or 3 CPUs, gives 1.07 s or 1.42 s against a 2.5 s half-allowance. In CI, `mise run test:unit` runs its leaves in parallel. So the lane's first-second burst lands while `test:unit:cli` (nextest with coverage), the visualiser and frontend builds and `frontend-licenses` are compiling on every core. The plan's own figure at 3× the per-daemon CPU, for slower cores (3.20 s Ubuntu, 4.27 s macOS), is already over 2.5 s before this co-tenancy is counted.

**Impact**: on the 3-CPU macOS runner, daemon start-up and cold-start margins could be consumed, giving intermittent margin-bound failures that two CI runs per OS may not reveal.

**Suggestion**: size the burst under the job's real co-tenancy, by sampling during a full `test:unit` run in CI or on a 3–4 CPU host. If the headroom is thin, cap the concurrency or order the lanes. Also say in the README what co-tenancy "safe" assumes.

---

### `tasks/test/unit.py:134-135` — Concurrency grows with every suite file, with no cap or trigger to re-measure
**Severity**: minor | **Confidence**: medium | **Lens**: Performance, Architecture

🔵 **Performance**

`_starting_every_suite_at_once` sets `--test-concurrency=len(suites)`. Every future suite file, including every split made to shorten the lane, raises the start-up burst: the peak went from 29 daemons at 17 files to 61 at 21. The wall-time benefit stays bounded by the slowest suite.

🔵 **Architecture**

This forms a loop with the README's advice to split slow suites: each split adds processes and daemons to the burst, with no ceiling. D3/D6 accept the burst as a risk, but they do not record this cumulative effect.

**Suggestion**: cap the value, e.g. `min(len(suites), _MAX_CONCURRENT_SUITES)`, set just above the number of slow suites. Or make adding a suite force a re-measure of the burst.

---

### `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/warm-up-runner.js:14` — Pair case separates slow from fast launches by exactly the allowance, as concurrency rises
**Severity**: minor | **Confidence**: medium | **Lens**: Correctness, Test Coverage

🔵 **Correctness**

`SLOWER_THAN_ANY_CONTENDED_FAST_LAUNCH_MS` is 5050 ms, and `atLeast` counts any launch of 5000 ms or more as slow. A fast launch that contention delays by 5 s would count as a second slow launch and fail `slowLaunches.length === 1`. The threshold was 11950 ms before, about 2.4 allowances. The same PR raises the start-up burst.

🔵 **Test Coverage**

The failure mode is a spurious failure, not a missed bug, so the case stays mutation-sensitive. But a flake here would read as the pay-once behaviour regressing.

**Suggestion**: D18 records the trust. When reading this PR's CI runs, check the `coldStarts` this case logs on failure. If you want headroom, `2 * CONTENTION_ALLOWANCE_MS` (≈10 s) still stays under the 14.3 s that holds the suite.

---

### `tests/unit/tasks/test_cargo_and_node_lanes.py:686-690` — Overriding the suite floor hides a concurrency taken from the floor constant
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage, Code Quality

🔵 **Test Coverage**

The test sets `_EXPECTED_DESIGN_AUTOMATION_SUITES` to `suite_count`, so the floor and the discovered count are equal. A mutation of `_starting_every_suite_at_once` to `f"--test-concurrency={_EXPECTED_DESIGN_AUTOMATION_SUITES}"` then passes every test. The override isn't needed: 23 discovered suites already clear a floor of 21.

**Suggestion**: drop the `monkeypatch.setattr(unit, "_EXPECTED_DESIGN_AUTOMATION_SUITES", suite_count)` line, so that the discovered count is strictly above the floor.

🔵 **Code Quality**

This test and the floor-refusal test repeat the same fake-tree setup, which could move into a helper named for the domain, e.g. `_a_tree_with_unit_suites(...)`.

---

### `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/supervised-daemons.js:10-16` — Protocol command constants copied across two fixture modules
**Severity**: minor | **Confidence**: high | **Lens**: Architecture, Code Quality

🔵 **Architecture**

`WARM_UP`, `STATUS` and `EVALUATION_THAT_NEVER_SETTLES` are defined identically here and in `__fixtures__/forked-daemon.js`. These are wire-protocol commands the daemon understands, so they belong to neither fixture. `daemon-latest-request-record.test.js` also keeps a local `status` next to the imported `STATUS`.

**Suggestion**: move the commands into one small `__fixtures__/daemon-commands.js` that both fixtures, or the suites, import.

---

### `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js:112-116` — Pair case repeats warm-up-runner's supervision setup, token literal included
**Severity**: minor | **Confidence**: medium | **Lens**: Code Quality

🔵 **Code Quality**

The pair case builds its `superviseDaemons` options inline: `token`, `tmpPrefix` and `resolveRuntime`. `followingTest` in `warm-up-runner.js` builds the same options. To do so, this file keeps its own copy of the fixture's token literal (D19).

**Suggestion**: export a small helper from the fixture, e.g. `supervisionOnTheRunner(resolveRuntime, overrides)`, for both to use, and drop the local `TEST_TOKEN`.

---

### `tasks/README.md:2901-2903` — README points to "PP-1107's plan" without its path
**Severity**: minor | **Confidence**: medium | **Lens**: Standards

🔵 **Standards**

Elsewhere `tasks/README.md` names the artefacts it means by repository path. Here it points only to "the figure recorded in PP-1107's plan", a work-item reference of the kind CLAUDE.md says goes stale.

**Suggestion**: state the threshold itself (half the contention allowance) and the figure, or give the plan's path.

---

### `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/forked-daemon.js:126` — Shared fixture still names its temp dirs and token after daemon-lifetime
**Severity**: suggestion | **Confidence**: medium | **Lens**: Architecture, Code Quality

🔵 **Architecture / Code Quality**

`withDaemon` now serves three suites, but its state dirs still take the `daemon-lifetime-` prefix and its token is `lifetimetoken…`. A leftover temp dir from another suite then points at the wrong one.

**Suggestion**: name the prefix after the fixture's role, e.g. `forked-daemon-`, or let callers pass it, as `superviseDaemons` does.

---

### `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js:108-110` — Describe wording and its runner helper name the same runner differently
**Severity**: suggestion | **Confidence**: low | **Lens**: Standards

🔵 **Standards**

The describe says "only just outlasts a contended fast one", but the helper and constant say "slower than any contended fast one". The other two runners' helpers follow their describe titles.

**Suggestion**: use one phrase for both.

---

## Per-Lens Results

### Architecture

**Summary**: Sound. The splits follow describe boundaries and rely on process-per-file isolation. The fixtures are cohesive with private internals, and the concurrency is computed. Small issues: protocol constants are copied across fixtures, a fixture-internal name still points at one suite, and the loop between splitting and unbounded concurrency is not recorded.

**Comments**: protocol constants copied (minor), the forked-daemon prefix and token naming (suggestion), splitting vs unbounded concurrency (suggestion). See the inline comments.

**General Findings**: two rules govern the suite floor (suggestion).

### Code Quality

**Summary**: Good. Domain-named helpers, and the `DesignAutomationLane` NamedTuple replaces positional unpacking. Minor duplication of protocol literals and supervision setup.

**Comments**: the pair case repeats the supervision setup and token (minor), forked-daemon names (suggestion), repeated fake-tree setup in the lane tests (suggestion).

**General Findings**: protocol literals in several fixtures (suggestion).

### Test Coverage

**Summary**: The shortened cases still fail when their behaviour breaks, and the splits are pure moves with per-case isolation. Gap: the lane test overrides the floor, hiding a concurrency taken from the floor constant.

**Comments**: floor override (minor), the pair case's headroom drops to the allowance (minor).

**General Findings**: only a manual check stops a split from swapping cases (suggestion).

### Correctness

**Summary**: The timing arithmetic is sound and the chain is unchanged. The marker claim makes exactly one daemon pay. The concurrency comes from the discovered suites and cannot be zero. The split files share no state. One risk: the pair case separates slow from fast by exactly the allowance.

**Comments**: the pair case's threshold vs contention (minor).

### Standards

**Summary**: Follows the executor's test-tree conventions closely. Minor: the README reference lacks a path, the describe wording and helper name differ, and the fixture name is one letter from the production module.

**Comments**: the README path (minor), the describe/helper wording (suggestion), the `supervised-daemons.js` name (suggestion, deferred to Additional Findings).

### Performance

**Summary**: Cuts wall time by removing serialised rounds. The main risk is the start-up burst, sized with the lane running alone, while CI runs it beside CPU-heavy lanes. Concurrency grows with suite count.

**Comments**: burst sizing ignores co-tenancy (major), no cap or re-measure trigger (minor).

**General Findings**: the lane is off the critical path, so measure the job too (minor); peak memory on macOS is unmeasured (minor).

---
*Review generated by /accelerator:review-pr*
