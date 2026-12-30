---
type: "plan"
id: "2026-12-29-PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites"
title: "Cut the Real Waits from the Design-Automation Unit Suites Implementation Plan"
date: "2026-12-29T17:55:47+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1107"
parent: "work-item:PP-1107"
derived_from: ["codebase-research:2026-12-29-PP-1107-design-automation-unit-suite-real-waits"]
relates_to: ["work-item:PP-1080", "work-item:PP-1022"]
reviewer: "Toby Clemson"
tags: ["build-system", "design-automation", "performance", "tests"]
revision: "a7a3ad3b73a00c3e67e4e7e7eafca67ec7f19e7a"
repository: "accelerator"
last_updated: "2026-12-30T17:04:18+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Cut the Real Waits from the Design-Automation Unit Suites Implementation Plan

## Overview

`test:unit:design-automation` takes 41.52 s (fast-class Ubuntu median) because
five suites sleep for real and the lane runs only three suite files at a time
on a 4-CPU runner. This plan starts every suite file at once, then works on
the suite that sets the lane's wall time — first splitting its top-level
`describe` blocks into files of their own so they run in parallel processes,
then shortening the waits that are incidental to what its cases assert —
until the suite that sets it has nothing honest left to cut. Contention
allowances, real-timing cases and production defaults stay as they are.

## Current State Analysis

From `meta/research/codebase/2026-12-29-PP-1107-design-automation-unit-suite-real-waits.md`:

- The lane (`tasks/test/unit.py:131-177`) runs
  `node --test --test-reporter=tap [--test-name-pattern …] <17 suites>` with
  node's default concurrency, `os.availableParallelism() - 1`: 3 on the
  4-CPU Ubuntu runner, 2 on the 3-CPU macOS runner, 15 locally.
- Locally the lane takes 37.3 s at `--test-concurrency=3`, 20.2 s at 17.
  At full concurrency the lane's wall time is its slowest suite run alone.
- Run alone: `daemon-lifetime` 20.1 s, `browser-warm-up` 19.3 s,
  `supervised-daemon` 17.9 s, `daemon` 9.9 s, `daemon-test-declaration`
  8.7 s; the other twelve under 0.3 s.
- Inside each slow file the cases of a `describe` run together, but the
  file's top-level `describe` blocks run one after another, so each file
  costs the sum of its describes' longest cases: `daemon-lifetime`
  9.8 + <1 + 5.9 + 4.9 s, `browser-warm-up` 14.7 + 3.0 + 0 + 2.5 s,
  `supervised-daemon` 6.2 + 11.2 + 1.1 s.
- `browser-warm-up`'s "a warm-up pays the slow first launch itself and
  reports it, so the following test is answered in time" (`:86`, 14.7 s) is
  real-timing: it asserts `launchMs ≥ SLOW_FIRST_LAUNCH_MS` on the daemon's
  clock and the following test inside a deadline across the fork. It is the
  lane's floor.

### Key Discoveries:

- The argv is pinned by two tests parametrised over both design-automation
  lanes (`tests/unit/tasks/test_cargo_and_node_lanes.py:616-662`, via
  `_DESIGN_AUTOMATION_LANES` at `:583-589`, unpacked by position at eight
  sites); `_UNIT_SUITES` (`:549-557`) repeats the lane's glob.
- `node --test` runs each file in its own process, so splitting a file's
  describes into separate files runs them in parallel with no shared
  process state, keeps every case's full name, and needs nothing beyond the
  per-file concurrency of Phase 1. Nesting the describes under one
  concurrent describe instead would put `supervised-daemon`'s process-wide
  `unhandledRejection` listener (`:318`, asserted empty at `:341`) across
  every block.
- Splitting takes `daemon-lifetime` to ≈10.8 s and `supervised-daemon` to
  ≈12.3 s, both below `browser-warm-up`'s floor, so PP-1107's Requirement 4
  loop converts no case in either. It ends in `browser-warm-up`, whose three
  controllable cases are converted last.
- The fake playwright-core takes its delays from the environment
  (`lib/__fixtures__/playwright-that-evaluates-in-node/node_modules/playwright-core/index.mjs:12-27`);
  its first launch is paid once across processes through a marker file
  (`:36-49`).

## Desired End State

- The lane passes `--test-concurrency=<discovered suite count>`.
- `daemon-lifetime`, `supervised-daemon` and `browser-warm-up` are split so
  that no suite file serialises long describes; the moved describes keep
  their names and cases; shared helpers live in `lib/__fixtures__/`.
- `browser-warm-up`'s three controllable cases run on shortened fake delays.
- Run alone, the slow-first-launch suite sets the lane's wall time at about
  14.7 s and has no controllable case left; every other suite runs alone in
  less.
- Locally the lane takes about 15 s; the fast-class Ubuntu median is at most
  21.5 s.
- The "Verification notes" appendix holds the classification, mutation
  runs, shared-state lists, measurements, burst sizing and CI evidence that
  PP-1107's Acceptance Criteria name.

## What We're NOT Doing

- Touching `test:integration:design-automation`, `daemon-runtime.test.js`,
  `test-run.js` or `supervised-daemon.js`.
- Changing any production default: the daemon's idle, wall-clock and
  acquisition budgets, `WALL_CLOCK_GRACE_MS`, the 3000 ms forced exit,
  `DIAGNOSIS_ALLOWANCE_MS`, the supervisor's 5000 ms kill grace.
- Lowering `CONTENTION_ALLOWANCE_MS`, or taking it out of any margin.
- Shortening margin-bound or real-timing cases.
- Converting cases in suites that do not set the lane's wall time
  (`daemon-lifetime`'s 13 and `supervised-daemon`'s 4 controllable cases,
  `daemon.test.js`, `daemon-test-declaration.test.js`); the classification
  records the change each would take, for a later item.
- Using `node:test` mock timers: every slow wait crosses into a forked
  daemon.
- Nesting describes under a concurrent wrapper (see Key Discoveries).

## Implementation Approach

Five phases, each mergeable alone and revertible on its own until a later
phase builds on it (Phase 5 builds on Phase 3; reverts then go in reverse
order), in the order PP-1107's Requirement 4 loop visits the suites. The
next split is chosen from the previous phase's recorded measurement; if it
shows `supervised-daemon` slower than `browser-warm-up`, Phases 3 and 4
swap. The figures below are expectations, not preconditions.

1. Measure and classify, then start every suite file at once.
2. Split `daemon-lifetime` (slowest run alone).
3. Split `browser-warm-up` (then slowest).
4. Split `supervised-daemon` (then slowest).
5. Convert the slow-first-launch suite's controllable cases: it now sets the
   wall time again and the loop ends there. This round saves about 0 s of
   wall time, because `:86` holds the suite; it is done because the loop
   ends only when the suite setting the wall time has no controllable case.

**How TDD applies.** Phase 1's flag is build-system behaviour and gets a
failing test first. Splits move cases without changing them; their checks
are the floors (case count unchanged, suite count raised to the new total),
the shared-state list and the repeated runs. Phase 5's conversions change no
production code, only how long a case waits; for each, the red step is the
mutation check: break the behaviour the case pins (named below), run the
case and see it fail; shorten; run it against the broken code again and see
it still fail; restore and see it pass.

**Measurement procedure** (every phase, same machine and commands):

```bash
cd skills/design/inventory-design/scripts/playwright
for suite in lib/*.test.js; do
  for run in 1 2 3; do
    /usr/bin/time -p node --test --test-reporter=tap "$suite" > /dev/null
  done
done
/usr/bin/time -p node --test --test-reporter=tap --test-concurrency=3 lib/*.test.js > lane-c3.tap
/usr/bin/time -p node --test --test-reporter=tap --test-concurrency="$(ls lib/*.test.js | wc -l)" lib/*.test.js > lane-all.tap
```

Record the commit, each suite's median real time, both lane times with
their user and sys time, every case of at least 1000 ms in `lane-all.tap`,
and the median of the phase's 20 repeated `mise run
test:unit:design-automation` runs.

**Burst sizing** (after Phase 1 and after Phase 4): sample the live daemons
while the lane runs (`while sleep 0.1; do pgrep -f 'run.js daemon' | wc -l; done`)
and record the peak; measure one daemon's start-up CPU (user + sys of a
single `withDaemon` start and stop, median of 5). The start-up burst is
peak × per-daemon start-up CPU over the runner's CPUs (4 Ubuntu, 3 macOS).
It must stay under half of `CONTENTION_ALLOWANCE_MS` on each OS; if not,
lower the setting through Phase 1 §5's search before going on.

**Case identity** after every split: the sorted full case names from
`lane-all.tap` (describe > case) equal the baseline's, recorded as an empty
diff.

**Local runs** check order dependence and determinism only; on 16 cores
they do not reproduce the runners' contention. The contention evidence
comes from CI.

**Contention evidence** for every phase: at least 2 CI `test-unit` jobs per
OS on the pull request's head, which contains the flag and every phase,
recorded with run IDs (D21); a job failing in another lane is recorded and
replaced. A failure of a margin-bound case reverts
that phase; no margin is shortened.

---

## Phase 1: Measure and classify, then start every suite file at once

### Overview

Record the baseline and the classification, then make the lane pass
`--test-concurrency` equal to the number of suite files it discovers.

### Changes Required:

#### 1. Baseline and classification

Run the measurement procedure and the burst sizing on `main`; record them
under "Verification notes → Baseline". Record the classification of the 48
slow cases from the research document under "Verification notes →
Classification": class and reason for each; for real-timing, its
real-clock assertion and what crosses a process boundary; for
margin-bound, its margin and the arithmetic; for controllable, the margins
guarding the phases before the one it hangs or delays, in
`request-phase-diagnosis.js`'s phase order. One entry differs from the
research document: `browser-warm-up`'s "the fake runner pays its slow first
launch once, even when two daemons launch together" (`:113`) is
controllable, not margin-bound — its first launch need only exceed a
contended fast launch by the allowance, `CONTENTION_ALLOWANCE_MS +
TIMER_GRANULARITY_MS`, so shortening it from 12000 ms to 5050 ms takes no
allowance from any margin.

#### 2. Failing tests first

**File**: `tests/unit/tasks/test_cargo_and_node_lanes.py`
**Changes**: model each lane as a named record carrying the runner options
its command passes, and read fields by name at every site:

```python
class DesignAutomationLane(NamedTuple):
    task: Callable[..., None]
    suites: list[Path]
    runner_options: list[str]


_DESIGN_AUTOMATION_LANES = {
    "test:unit:design-automation": DesignAutomationLane(
        unit.design_automation,
        _UNIT_SUITES,
        [f"--test-concurrency={len(_UNIT_SUITES)}"],
    ),
    "test:integration:design-automation": DesignAutomationLane(
        integration.design_automation,
        _RUNTIME_SUITES,
        [],
    ),
}
```

Both argv tests expect the options between the reporter and the filter or
suites:

```python
lane = _DESIGN_AUTOMATION_LANES[mise_task]
...
assert shlex.split(_suite_command(context)) == [
    "node",
    "--test",
    "--test-reporter=tap",
    *lane.runner_options,
    *map(str, lane.suites),
]
```

Rename `test_a_design_automation_lane_runs_its_command_unchanged_unfiltered`
to `test_a_design_automation_lane_runs_its_command_with_its_runner_options`.
`mise run test:unit:tasks --filter design_automation`: the unit
parametrisations fail, the integration ones pass. Also first:
`test_the_unit_design_automation_lane_starts_every_discovered_suite_at_once`,
which points the lane at a fake playwright root holding a different number
of suites (monkeypatching `unit.repo_root` and the floor) and expects
`--test-concurrency=<that number>`, so a literal 17 fails it.

#### 3. The flag

**File**: `tasks/test/unit.py`

```python
def _starting_every_suite_at_once(suites: Sequence[Path]) -> str:
    return f"--test-concurrency={len(suites)}"
```

passed as its own part of `command_line(...)` between
`"node --test --test-reporter=tap"` and `selection.node_test()`.

#### 4. Lane documentation

**File**: `tasks/README.md`
**Changes**: a short "### The design-automation unit lane" section beside
"### The design-automation runtime lane": the lane starts every suite file
at once, so its wall time is its slowest suite's; the suites mostly sleep,
which is what makes that safe on 3–4 CPUs; a suite whose describes would
serialise long waits is split into files rather than nested; a suite with
real CPU load is a reason to revisit the setting, re-measuring the burst
against the figure recorded after Phase 4.

#### 5. Concurrency runs

On the commit that changes only the flag: 20 local lane runs in a row
(`for i in $(seq 20); do mise run test:unit:design-automation || break; done`)
and the contention evidence from the pull request's head (D21). If a run fails in this lane, search
between the suite count and today's default of 3, bisecting; a setting
passes only with the same 20 local runs and CI evidence, and the boundary is
pinned by a recorded failing run at the value just above the one kept. A
kept cap ends the loop here: Phases 2–5 are re-planned against it. A kept value below the suite count replaces
`_starting_every_suite_at_once` with a module constant named for its
constraint beside `_EXPECTED_DESIGN_AUTOMATION_SUITES`, test first.

### Success Criteria:

#### Automated Verification:

- [x] The argv tests fail before the flag and pass after:
      `mise run test:unit:tasks --filter design_automation`
- [x] The lane passes with 231 cases: `mise run test:unit:design-automation`
- [x] 20 consecutive local lane runs pass
- [x] `mise run build-system:check` exits 0

#### Manual Verification:

- [x] The contention evidence (≥2 CI `test-unit` jobs per OS on the pull
      request's head, which contains the flag) passes
- [x] Baseline, after-Phase-1 measurement and burst sizing are recorded

---

## Phase 2: Split `daemon-lifetime`

### Overview

`daemon-lifetime` (20.1 s alone) is the slowest suite. Moving its last two
describes into files of their own leaves it at its first two describes,
about 10.8 s (9.8 + <1).

### Changes Required:

**Files**: `skills/design/inventory-design/scripts/playwright/lib/`

- `__fixtures__/forked-daemon.js` (new): only the helpers and constants
  that two or more of the split files use (`withDaemon`, `forkedDaemon`,
  `post`, `evaluation`, `WARM_UP`, `BUDGET_THAT_NEVER_RUNS_OUT`,
  `WALL_CLOCK_GRACE_MS`, …), exported. `forkedDaemon` resolves `run.js`
  from the fixture's own directory (`'../../run.js'`) and imports are
  rewritten for the new location; nothing else changes. A helper with one
  consumer (`assertBetween`, `recordWarnings`, …) moves with its describe.
  `TEST_TOKEN` stays local to each file.
- `daemon-lifetime.test.js`: keeps "the daemon's lifetime" and "a daemon
  whose parent is gone", importing the helpers.
- `daemon-latest-request-record.test.js` (new): "the record of the latest request",
  moved unchanged.
- `daemon-browser-acquisition.test.js` (new): "a bounded browser acquisition",
  moved unchanged.
- `tests/unit/tasks/test_cargo_and_node_lanes.py`, first:
  `test_the_unit_design_automation_lane_refuses_fewer_suites_than_its_floor`
  (a fake playwright root with one suite fewer than the floor), and
  `test_the_unit_design_automation_suite_floor_counts_every_suite_file`
  (`unit._EXPECTED_DESIGN_AUTOMATION_SUITES == len(_UNIT_SUITES)`), which
  goes red at the split.
- `tasks/test/unit.py`: `_EXPECTED_DESIGN_AUTOMATION_SUITES` 17 → 19.

Shared-state list ("Verification notes → Shared state"): each `withDaemon`
has its own `mkdtemp` state dir and `playwright.log`; env is passed per fork
and never mutated; pids are per case; no module-level state is mutable.

### Success Criteria:

#### Automated Verification:

- [x] The argv test now expects `--test-concurrency=19` and passes
- [x] Each of the three files passes alone; `daemon-lifetime.test.js` runs
      alone in under 12 s
- [x] The lane passes with 231 cases and 19 suites:
      `mise run test:unit:design-automation`
- [x] 20 consecutive local lane runs pass; `mise run check` exits 0

#### Manual Verification:

- [x] `jj diff` shows moves plus import and path rewrites only
- [x] Contention evidence passes; measurement recorded

---

## Phase 3: Split `browser-warm-up`

### Overview

`browser-warm-up` (19.3 s alone) is now the slowest. Moving its first
describe into a file of its own leaves that file at about 14.7 s (held by
`:86`) and the rest at about 5.5 s.

### Changes Required:

**Files**: `skills/design/inventory-design/scripts/playwright/lib/`

- `__fixtures__/warm-up-runner.js` (new): what both files use — the timing
  constants, `atLeast`, and `againstTheFakeBrowser(env)` exported as
  `fakeBrowserRuntime(env)`, the name saying it returns a runtime resolver.
  `onARunnerWhoseFirstLaunchIsSlow` and `followingTest` move with their
  describe until Phase 5 gives them a second user.
- `browser-warm-up-slow-first-launch.test.js` (new): "a runner whose first Chromium launch
  is slow", moved unchanged.
- `browser-warm-up.test.js`: keeps "a warm-up that does not complete", "the
  warm-up report" and "the lane's warm-up entry point".
- `tasks/test/unit.py`: suites floor 19 → 20, after the floor test goes red.

Shared-state list: per-case `mkdtemp` marker dirs and pid logs; env copied,
never mutated; the first-launch marker is per case, so it cannot pass
between files.

### Success Criteria:

#### Automated Verification:

- [x] The argv test expects `--test-concurrency=20` and passes
- [x] Both files pass alone; `browser-warm-up-slow-first-launch.test.js` runs alone in
      about 15 s
- [x] The lane passes with 231 cases and 20 suites
- [x] 20 consecutive local lane runs pass; `mise run check` exits 0

#### Manual Verification:

- [x] Moves plus import rewrites only; constants and bounds of `:76`,
      `:86`, `:156` untouched
- [x] Contention evidence passes; measurement recorded

---

## Phase 4: Split `supervised-daemon`

### Overview

`supervised-daemon` (17.9 s alone) is now the slowest. Moving its first
describe into a file of its own leaves that file at about 6.2 s and the
rest at about 12.3 s. `:315`'s `unhandledRejection` listener keeps exactly
the siblings it has today.

### Changes Required:

**Files**: `skills/design/inventory-design/scripts/playwright/lib/`

- `__fixtures__/supervised-daemons.js` (new): what both files use —
  `againstTheFakeBrowser(options)` exported as
  `supervisionAgainstTheFakeBrowser(options)`, `supervisedRejection`,
  `assertArrivedAtItsBound`, `DEADLINE_MS`, `CASE_TIMEOUT_MS` and the
  shared command constants. `withReplyWithholdingRelay` and `untilAnswered`
  move with the phases describe. The unused `IDENTITY_NEVER_HANDED_OVER`
  (`:66`) is deleted first, as its own change.
- `supervised-daemon-phases.test.js` (new): "a supervised daemon wait that
  does not complete names its phase", moved unchanged.
- `supervised-daemon.test.js`: keeps "a supervision settles on time and
  leaves no daemon behind" and "a supervised command reports the cold
  start it paid".
- `tasks/test/unit.py`: suites floor 20 → 21, after the floor test goes red.

Shared-state list: as today within each file; the new file shares no
process with `:315`.

### Success Criteria:

#### Automated Verification:

- [x] The argv test expects `--test-concurrency=21` and passes
- [x] Both files pass alone, each in under 13 s
- [x] The lane passes with 231 cases and 21 suites
- [x] 20 consecutive local lane runs pass; `mise run check` exits 0

#### Manual Verification:

- [x] Moves plus import rewrites only
- [x] Contention evidence passes; measurement and burst sizing recorded

---

## Phase 5: Convert the slow-first-launch suite's controllable cases

### Overview

`browser-warm-up-slow-first-launch.test.js` (≈14.7 s) sets the wall time again. Its
controllable cases are converted; `:86` is real-timing and `:76`
margin-bound, so the loop ends with no controllable case left in the suite
that sets the wall time. The lane's wall time does not change; this round
is recorded with that expectation.

### Changes Required:

**Files**: `lib/browser-warm-up-slow-first-launch.test.js`, `lib/browser-warm-up.test.js`,
`lib/__fixtures__/warm-up-runner.js`

| Case | Change | Mutations that must fail it |
|---|---|---|
| a warm-up does not spare the following test its own daemon's load of playwright-core (`:100`) | moves to `browser-warm-up.test.js` under a new `describe('a runner that pays only its playwright-core load', …)`, on `onARunnerThatPaysOnlyItsLoad` (`firstLaunchMs: 0`, `importMs: PER_PROCESS_LOAD_MS`, a per-case marker dir); nothing in it asserts on a launch, so the 12 s first launch is incidental | (a) the fake pays its import once across processes, like its first launch, so the warm-up spares the following daemon its load — recorded failing at the following test's `loadMs` assertion; (b) the daemon stamps the load's start after the import |
| the fake runner pays its slow first launch once, even when two daemons launch together (`:113`) | moves to `browser-warm-up.test.js` under a new `describe('a runner whose first launch only just outlasts a contended fast one', …)`, on `onARunnerWhoseFirstLaunchIsSlowerThanAnyContendedFastOne` (`firstLaunchMs: SLOWER_THAN_ANY_CONTENDED_FAST_LAUNCH_MS = CONTENTION_ALLOWANCE_MS + TIMER_GRANULARITY_MS`, `importMs: 0`), judging slow launches against that constant | (a) the fake pays the first launch in every process; (b) the fake never pays it |
| warms up against the runtime trees, prints its cold start, exits 0 and leaves no daemon (`:237`) | keeps its scratch-owned marker dir; pins `FAKE_PLAYWRIGHT_IMPORT_MS: '0'`; `ENTRY_POINT_FIRST_LAUNCH_MS` 2000 → 1000; records the load L measured under the full-concurrency lane and the mutation margin `1000 − 50 − L` | `warmUpReport` swaps launch and load, keeping the sum |

`onARunnerWhoseFirstLaunchIsSlow`, `onARunnerThatPaysOnlyItsLoad` and
`onARunnerWhoseFirstLaunchIsSlowerThanAnyContendedFastOne` are thin
wrappers over one `onARunner({ firstLaunchMs, importMs }, exercise)` in
`warm-up-runner.js` that owns the marker dir's lifecycle; `followingTest`
moves there too. Afterwards `browser-warm-up-slow-first-launch.test.js`
holds only the cases on the runner whose first launch outlasts the
following test's deadline (`:76`, `:86`).
`PER_PROCESS_LOAD_MS`, `FOLLOWING_TEST_DEADLINE_MS`,
`SLOW_FIRST_LAUNCH_MS` and `WARM_UP_DEADLINE_MS` do not change, so `:76`,
`:86` and `:156` keep their deadlines and bounds.

### Success Criteria:

#### Automated Verification:

- [x] Each mutation fails its case before and after shortening, and the
      case passes once restored
- [x] The lane passes with 231 cases and 21 suites
- [x] 20 consecutive local lane runs pass
- [x] `mise run` exits 0

#### Manual Verification:

- [x] No converted case has fewer `assert` calls; any changed assertion is
      listed beside its replacement
- [x] Contention evidence passes; final measurement recorded
- [ ] Final-code runs: at least 5 CI `test-unit` jobs per OS pass
      `test:unit:design-automation`
- [ ] At least 5 fast-class Ubuntu runs of the final code, before merge,
      compared with the baseline:
      `mise run measure:compare-ci --os ubuntu --figure 'task:test-unit/test:unit:design-automation' --baseline 52356925128/2 --baseline 52357375576/4 --baseline 52378081926/4 --baseline 52395678104/2 --baseline 52405734124/2 --baseline 52500706311/1 --baseline 52506185380/5 --baseline 52533816980/1 --candidate <run>/<attempt> …`,
      median at most 21.5 s; slow-class Ubuntu and macOS medians recorded
      against 43.92 s and 52.19 s. If above 21.5 s, the notes list every
      case of at least 1000 ms in the slow-first-launch suite's final TAP,
      each real-timing or margin-bound, with its `duration_ms`

---

## Testing Strategy

### Unit Tests:

- The lane's argv per lane, pinning the discovered suite count (Phases 1–4).
- The lane's suite floor at each split.

### Converted cases:

- One or two mutation runs per converted case (Phase 5).

### Repeated runs:

- 20 local runs per phase; ≥2 CI `test-unit` jobs per OS on the pull
  request's head, which contains every phase;
  5 final-code jobs per OS; PP-1107's 20-job post-merge observation per OS.

The lasting guards are the argv tests (the flag) and the suite-floor tests
(a split file going missing). The CI comparison is one-off evidence; a
per-suite duration guard against a later change re-serialising a file is
out of scope.

## Performance Considerations

| Point | Lane, local, all suites at once | Slowest suite | CI fast-class Ubuntu (expected) |
|---|---|---|---|
| Baseline (`--test-concurrency=3`: 37.3 s) | 20.2 s | daemon-lifetime 20.1 s | 41.5 s |
| After Phase 1 | 20.2 s | daemon-lifetime 20.1 s | ≈22–25 s |
| After Phase 2 | ≈19.3 s | browser-warm-up 19.3 s | — |
| After Phase 3 | ≈17.9 s | supervised-daemon 17.9 s | — |
| After Phase 4 | ≈15 s | slow-first-launch ≈14.7 s | ≈16–19 s |
| After Phase 5 (`browser-warm-up.test.js` ≈8 s) | ≈15 s | slow-first-launch ≈14.7 s | ≈16–19 s |

Running every file at once raises the number of daemons forked together:
today a 3-CPU macOS runner runs two files, one describe each, so at most
about 24 daemons; after Phase 4 about 70 start within the first second.
Each start-up (node plus the fake playwright-core) is mostly CPU, and the
start-up and cold-start margins take that burst. The burst sizing turns
that into a figure; the per-phase contention evidence, the final-code runs
and the post-merge observation test it.

## Assumptions

- `supervised-daemon`'s `DEADLINE_MS = 6000` and `daemon-lifetime`'s idle
  budgets are read as margins although they do not name the allowance: each
  is the only guard on a phase completing under contention. The plan's
  floor does not depend on this reading, since neither suite sets the wall
  time after Phases 2 and 4.
- Moving describes into new files changes no case's name, so
  `--test-name-pattern` filters select the same cases.
- PP-1107's Requirement 3 says the suite and case floors "stay as they
  are". The plan reads that as "are not weakened": the case floor stays at
  231, and the suite floor rises with each split (17 → 21), so a split file
  that goes missing fails the lane. Its Acceptance Criterion ("at least 17
  suites") holds either way.

## Verification notes

### Baseline

Measured 2026-12-29 on the 16-core Mac (`hw.ncpu` 16), node v22.23.4 from
`mise`, with the plan's measurement procedure. The suites and the lane task
measured are those of `main@origin` `77461975` (this work's base
`c5a37b17` differs from it nowhere under `skills/design/` or
`tasks/test/`). The machine is shared with other workspaces' runs, so each
timing started only once the one-minute load average was below 16, and the
load was recorded before and after it. The suite and lane timings started
at loads of 4.1 to 15.9; three suite runs ended above 16 (16.9, 18.3,
21.3), each within its suite's spread.

| Suite, run alone (median of 3) | Real |
|---|---|
| daemon-lifetime | 19.92 s |
| browser-warm-up | 19.34 s |
| supervised-daemon | 17.73 s |
| daemon | 10.36 s |
| daemon-test-declaration | 8.48 s |
| the other twelve | each ≤ 0.25 s |

| Lane | Real / user / sys | Load before / after |
|---|---|---|
| `--test-concurrency=3` | 36.63 / 4.97 / 1.04 s | 10.0 / 6.8 |
| `--test-concurrency=17` | 20.02 / 5.24 / 1.15 s | 6.8 / 6.0 |

Both lane runs executed 231 cases, 231 passing, none skipped. The order of
the slowest suites matches the research document's.

The `--test-concurrency=17` TAP output is Requirement 1's TAP, kept at
`meta/measurements/2026-12-29-PP-1107-baseline-lane-all.tap`. Its 47 cases
of at least 1000 ms are the research document's 48 slow cases less
`supervised-daemon`'s `:590` (560 ms in this run, 1094 ms in the
research's); `:590` stays in the classification.

20 repeated `mise run test:unit:design-automation` runs of the baseline
lane task: 20 passed, median 20.56 s (20.48–22.18 s), each started at a
load below 16 (3.9–15.5); run 4, the slowest at 22.18 s, ended at a load of 50.6.
Locally the baseline lane already starts 15 suites at once, node's default
of `os.availableParallelism() - 1` on 16 CPUs, so the local figure barely
moves with the flag; the `--test-concurrency=3` lane is the runners'
baseline.

### Burst sizing

Taken at the Phase 1 setting (every suite file at once; 17 suites), at
loads of 5.4 to 6.0:

- Peak live daemons of this workspace's executor, sampling `pgrep -f
  '<playwright dir>/run.js daemon'` every 0.1 s while the lane ran: **29**.
- One daemon's start-up and stop, user + sys of a probe that forks
  `run.js daemon` as `withDaemon` does, waits for `server-info.json` and
  stops it (median of 5): 0.07 s; with one warm command through the fake
  playwright-core: 0.08 s; a bare `node` process: 0.01 s. Per daemon,
  0.07 s is used, the probe's own node start included.
- Start-up burst: 29 × 0.07 s = 2.03 CPU-seconds; over 4 CPUs (Ubuntu)
  **0.51 s**, over 3 CPUs (macOS) **0.68 s**, against half the allowance,
  2.5 s. It stays under on each OS; at three times the per-daemon CPU, for
  the runners' slower cores, the macOS figure would be 2.03 s, still under.

### Classification

Phase order is `request-phase-diagnosis.js`'s: start-up, cold start
(loading playwright-core, launching the browser, setting up the page),
command, reply. Durations are the baseline `lane-all` TAP's. Per the Decision Log (D1),
`supervised-daemon`'s `DEADLINE_MS = 6000` and `daemon-lifetime`'s idle
budgets are margins. The allowance is `CONTENTION_ALLOWANCE_MS = 5000`;
`TIMER_GRANULARITY_MS = 50`.

Margins that guard earlier phases, named once here and referred to below:

- **WL-start-up**: `daemon-lifetime`'s `withDaemon` waits for
  `server-info.json` with `eventually(…, CONTENTION_ALLOWANCE_MS)`.
- **WL-idle**: `daemon-lifetime`'s idle budget (`idleMs`, 2000–4000 ms),
  armed at listen, the only deadline over "ready → first request accepted".
  A case run with `BUDGET_THAT_NEVER_RUNS_OUT` (120000 ms) has no WL-idle
  guard.
- **WL-seen**: `daemon-lifetime`'s `browserEventsSeen`, `evaluationsStarted`
  and `stopRecord` waits, each `eventually(…, CONTENTION_ALLOWANCE_MS)` or
  given an allowance-sized window.
- **SD-deadline**: `supervised-daemon`'s `DEADLINE_MS = 6000`, armed at
  `run()`, the only guard on start-up and cold start (≈0.3–0.6 s
  uncontended, about one allowance of slack).
- **SD-bound**: `assertArrivedAtItsBound`'s `bound + CONTENTION_ALLOWANCE_MS`.
- **BW-following**: `browser-warm-up`'s `FOLLOWING_TEST_DEADLINE_MS =
  PER_PROCESS_LOAD_MS + DAEMON_START_UP_MS + CONTENTION_ALLOWANCE_MS`
  (7000 ms), guarding the following test's start-up and load.
- **BW-warm-up**: `WARM_UP_DEADLINE_MS = PER_PROCESS_LOAD_MS +
  SLOW_FIRST_LAUNCH_MS + CONTENTION_ALLOWANCE_MS` (18000 ms), guarding the
  warm-up's start-up, load and slow launch.

#### `browser-warm-up.test.js`

| Case (line, ms) | Class | Reason |
|---|---|---|
| without a warm-up, the slow first launch fails the following test in its cold start (`:76`, 7003) | margin-bound | it waits out BW-following (1000 + 1000 + 5000 = 7000 ms) and asserts the deadline fires in cold start; the wait is the margin itself, so any cut takes allowance from the margin guarding start-up and load |
| a warm-up pays the slow first launch itself and reports it, so the following test is answered in time (`:86`, 14166) | real-timing | asserts `warmUp.launchMs ≥ SLOW_FIRST_LAUNCH_MS − 50` and `following.coldStart.launchMs < SLOW_FIRST_LAUNCH_MS − CONTENTION_ALLOWANCE_MS` on the daemons' clocks, and the following test answered inside BW-following; the first-launch marker file crosses from the warm-up's daemon to the following test's |
| a warm-up does not spare the following test its own daemon's load of playwright-core (`:100`, 14191) | controllable | asserts only `loadMs ≥ PER_PROCESS_LOAD_MS − 50` for both daemons; the 12 s first launch it delays (cold start, launching) is incidental. Guarding earlier phases: BW-warm-up (start-up, load), BW-following (start-up, load) |
| the fake runner pays its slow first launch once, even when two daemons launch together (`:113`, 13156) | controllable (differs from the research document's margin-bound) | it need only tell the one slow launch from a contended fast one, so the first launch need only exceed `CONTENTION_ALLOWANCE_MS + TIMER_GRANULARITY_MS` (5050 ms); shortening 12000 → 5050 ms takes no allowance from a margin. The phase it delays is cold start (launching). Guarding earlier phases: BW-warm-up (start-up, load) |
| a warm-up whose launch never returns rejects in its cold start at its deadline, leaving no daemon (`:156`, 3030) | real-timing | asserts the rejection arrived between `deadlineMs − 50` and `deadlineMs + CONTENTION_ALLOWANCE_MS` on the test's clock, the deadline firing in a forked daemon's cold start; 3000 ms is already below a full start-up guard |
| warms up against the runtime trees, prints its cold start, exits 0 and leaves no daemon (`:237`, 2105) | controllable | `ENTRY_POINT_FIRST_LAUNCH_MS` (2000, used only here) need only be told apart from the load in the printed report. The phase it delays is cold start (launching). Guarding earlier phases: the entry point's own warm-up deadline (production default, unchanged) over start-up and load |

#### `daemon-lifetime.test.js`

| Case (line, ms) | Class | Reason |
|---|---|---|
| a signal stop records the request it interrupted (`:225`, 3161) | controllable | the 3000 ms is the daemon's forced exit, paid because the keep-alive socket holds `server.close` open; sending with `Connection: close` removes it. Delays the stop after the command. Guarding earlier phases: WL-start-up, WL-seen |
| a daemon that stops with no traffic records start-up as its last activity (`:251`, 2084) | margin-bound | WL-idle (2000 ms) is the only guard on the test seeing start-up before the daemon idles out |
| an answered command is the daemon's last activity (`:269`, 3185) | controllable | `evaluation(3000)` need only be ≫ 50 ms. Delays the command. Guarding earlier phases: WL-start-up, WL-seen |
| an invalid request still lets the daemon go idle (`:288`, 2131) | margin-bound | WL-idle (2000 ms) |
| a refused request neither counts as in flight nor restarts the idle period (`:305`, 2632) | margin-bound | WL-idle (2000 ms); the 500 ms refusal-interval tail alone is controllable |
| a client that abandons a running command still lets the daemon go idle (`:329`, 2181) | margin-bound | WL-idle |
| pipelined requests on a dropped connection still let the daemon go idle (`:347`, 2177) | margin-bound | WL-idle |
| a cold start that outlasts the idle budget is answered (`:377`, 8134) | controllable | the launch need only exceed the 4000 ms idle budget by more than the granularity, both in one process. Delays cold start (launching). Guarding earlier phases: WL-start-up, WL-idle |
| a command that outlasts the idle budget is answered (`:385`, 8156) | controllable | as `:377`, for the evaluation. Delays the command. Guarding earlier phases: WL-start-up, WL-idle, WL-seen (cold start) |
| idle time counts from the last response (`:394`, 6142) | controllable | the evaluation need only be ≫ 50 ms. Delays the command. Guarding earlier phases: WL-start-up, WL-idle, WL-seen |
| a late request is served and restarts the idle period (`:420`, 9630) | controllable | the duration need only exceed budget − sleep (2500 ms) plus the granularity. Delays the command. Guarding earlier phases: WL-start-up, WL-idle |
| an overlapping request does not end the idle period early, and both ending lets the daemon go idle (`:445`, 7130) | controllable | the duration need only exceed the 2000 ms budget plus the granularity. Delays the command. Guarding earlier phases: WL-start-up, WL-idle, WL-seen |
| a command that ignores its timeout still stops the daemon at its own backstop when another overlaps it (`:474`, 3130) | real-timing | asserts `shutdown_began ≥ sentAt + 3000 − 50` across the test and daemon processes |
| a page setup that wedges is answered by the acquisition budget, and the wall clock, started once the page is ready, never fires (`:505`, 4132) | controllable | the budget need only exceed the wall clock plus the fixed 2000 ms grace plus the granularity, in one process. Delays cold start (page setup). Guarding earlier phases: WL-start-up, WL-idle |
| the backstop's answer is the one recorded, and an operation that settles after it changes nothing (`:669`, 5569) | real-timing (backstop part) | asserts the backstop's answer at its 3000 ms window across processes, as `:474`; the fixed `sleep(lateBy + 1000)` alone is controllable |
| a wedged page setup is answered as timed out in page setup, its browser closed, and the next command launches afresh (`:753`, 1068) | controllable | the shared `budget = 1000` need only outlast the real import and launch. Delays cold start (page setup). Guarding earlier phases: WL-start-up, WL-idle |
| a fast cold start's budget, once its time has passed, neither closes the browser nor touches a later warm command (`:775`, 1569) | controllable | the budget and the sleep past it need only order the warm command after the budget. Delays the command. Guarding earlier phases: WL-start-up, WL-idle |
| a daemon stopped during a slow launch closes the browser when it arrives, and exits (`:797`, 3086) | margin-bound (fixed) | set by the daemon's hard-coded 3000 ms forced exit; changing it is a production change, out of scope |
| an abandoned launch that arrives late neither replaces nor closes the next command's browser, nor touches its record (`:814`, 3089) | controllable | asserts no time; the late arrival need only follow the next command's round trip. Delays cold start (launching). Guarding earlier phases: WL-start-up, WL-idle |
| a launch that outlasts its budget is answered as timed out, its late browser closed, and the next command launches afresh (`:843`, 3109) | real-timing | bounds the budget's answer on a real clock; its floor is the fixed 2000 ms grace |
| a load of playwright-core that outlasts its budget is answered as timed out in launch, and its attempt never launches Chromium (`:883`, 2586) | controllable | the import need only outlast the shared budget. Delays cold start (loading). Guarding earlier phases: WL-start-up, WL-idle |
| a daemon stopped while playwright-core loads launches no Chromium once the load ends (`:911`, 3085) | margin-bound (fixed) | set by the 3000 ms forced exit, as `:797` |
| a cold command that ignores its timeout is stopped by a backstop started once its page is ready (`:931`, 4588) | controllable | both stamps come from the daemon; launch and wall clock can shrink. Delays cold start (launching) and the command. Guarding earlier phases: WL-start-up |

`describe("a bounded browser acquisition")`'s `const budget = 1000` is
shared by `:753`, `:775`, `:814`, `:843` and `:883`; a change to it would
extend this classification to every user. No phase of this plan changes it.

#### `supervised-daemon.test.js`

| Case (line, ms) | Class | Reason |
|---|---|---|
| a daemon that never starts up is named in start-up at the deadline (`:109`, 6026) | controllable | start-up is the first phase, so no margin guards an earlier one; an injected `deadlineMs` keeps it failing in start-up. Guarding earlier phases: none |
| a daemon that does not start within its start-up budget fails start-up at once (`:127`, 1036) | controllable | `startUpMs: 1000` need only be below SD-deadline. Guarding earlier phases: none |
| a launch that never returns is named in cold start, with its request and command (`:147`, 6000) | margin-bound | SD-deadline guards start-up; ≤0.6 s of it is not allowance |
| a load of playwright-core that never finishes is named in cold start, loading playwright-core (`:165`, 6001) | margin-bound | SD-deadline |
| a page setup that never finishes is named in cold start, after Chromium launched (`:183`, 6001) | margin-bound | SD-deadline |
| a command that never settles is named in its command (`:200`, 6001) | margin-bound | SD-deadline guards start-up and cold start |
| an answer that never arrives is named in its reply (`:219`, 6060) | margin-bound | SD-deadline guards start-up, cold start and the command |
| a daemon stopped while its answer is withheld shows its stop record in the reply's diagnosis (`:241`, 6059) | margin-bound | SD-deadline must cover start-up, `untilAnswered`'s 5000 ms and the stop record |
| a daemon stopped during a launch that never returns loses the connection before the deadline (`:266`, 3160) | real-timing | orders the daemon's 3000 ms forced exit against SD-deadline across processes |
| a body that overruns with no daemon wait pending is stopped at the deadline, and can start no daemon after it (`:315`, 6605) | controllable | wholly in-process, no daemon forked; an injected `deadlineMs` keeps the assertion. Guarding earlier phases: none (no daemon phase) |
| a supervision's directories are removed once it settles, whether it passes or its deadline does (`:437`, 6092) | margin-bound | SD-deadline; a deadline firing in start-up would leave the directory list empty and pass vacuously |
| a passed deadline leaves no daemon running, and its browser is closed (`:498`, 6029) | margin-bound | SD-deadline guards start-up and cold start |
| a daemon wedged in its shutdown neither delays the deadline nor survives it (`:518`, 11049) | margin-bound (deadline part) | SD-deadline; the 5000 ms `SIGKILL_GRACE_MS` part is controllable only once the grace is a per-supervision option (a test-support change) |
| a daemon wedged in its shutdown takes its browser's processes with it when it is killed (`:536`, 11076) | margin-bound (deadline part) | as `:518` |
| a command whose browser acquisition timed out reports no cold start (`:590`, 560) | controllable | the 500 ms budget need only be below the 1500 ms slow launch. Delays cold start (launching). Guarding earlier phases: SD-deadline (start-up) |

#### `daemon-test-declaration.test.js`

| Case (line, ms) | Class | Reason |
|---|---|---|
| runs under node --test, failing before its timeout named by phase, reporting cold starts and leaving no daemon (`:53`, 8501) | real-timing (hung-command part) | asserts the hung command's `durationMs ≥ 3000 − 50` in the nested run's TAP, beating node's 4000 ms timeout by `DIAGNOSIS_ALLOWANCE_MS` across processes; the ≈5 s `SIGKILL_GRACE_MS` part is controllable only with the grace option |

#### `daemon.test.js`

| Case (line, ms) | Class | Reason |
|---|---|---|
| daemon-stop writes server-stopped.json and removes state files (`:143`, 2358) | controllable | the fixed 2000 ms sleep could poll with `eventually`. Delays the stop after the command. Guarding earlier phases: `waitForInfo(dir, 5000)` (start-up) |
| idle timer shuts down daemon and writes server-stopped.json (`:168`, 1858) | controllable | the fixed 1500 ms sleep after a 300 ms idle budget could poll. Guarding earlier phases: `waitForInfo(dir, 5000)` (start-up) |
| Playwright's launch timeout is the acquisition budget left at the launch, plus one second (`:530`, 1723) | controllable | the 1000 ms load could shrink with the budget. Delays cold start (loading). Guarding earlier phases: none |

No case outside `browser-warm-up.test.js` is converted by this plan (see
D2); no real-timing or margin-bound case has a deadline or bound
shortened, and D23 and D24 raise nine cases' limits.


### Concurrency runs

On `92791b1b` ("Start every design-automation unit suite at once"), 20
`mise run test:unit:design-automation` runs in a row: 20 passed, each with
231 cases, median 20.57 s (20.48–21.28 s), each started at a load below 16
(4.9–14.8); run 12 ended at a load of 19.7. No run failed, so no lower
setting was searched for.

The contention evidence for the flag comes from the pull request's own CI
runs (D21): at least 2 `test-unit` jobs per OS on its head, which contains
the flag.

### Shared state

`daemon-lifetime` split (`daemon-lifetime.test.js`,
`daemon-latest-request-record.test.js`,
`daemon-browser-acquisition.test.js`, helpers in
`__fixtures__/forked-daemon.js`):

- Each `withDaemon` makes its own `mkdtemp` state dir, holding its own
  `playwright.log`, and removes it when the case ends; the parent-gone
  case makes and removes its own.
- Env is passed to each fork as a fresh object built from `process.env`
  and the case's own additions; nothing assigns to `process.env`.
- Daemon pids are per case: each `withDaemon` kills and awaits its own
  child; the parent-gone case kills its parent and its orphan.
- No module-level state is mutable: the fixture's module scope holds only
  constants and functions, and so does each suite's.
- The moved describes run in processes of their own, so nothing of one
  file's process (listeners, timers, module state) reaches another.

`browser-warm-up` split (`browser-warm-up.test.js`,
`browser-warm-up-slow-first-launch.test.js`, helpers in
`__fixtures__/warm-up-runner.js`):

- Each slow-first-launch case makes its own `mkdtemp` marker dir through
  `onARunnerWhoseFirstLaunchIsSlow` and removes it when the case ends, so
  the first-launch marker is per case and cannot pass between files; the
  never-returning-launch and entry-point cases make and remove their own
  scratch dirs and pid logs.
- Each supervision's state dirs are `mkdtemp`s of its own, made and
  removed by `superviseDaemons`.
- Env is passed as a fresh object per runtime resolution or spawn, built
  from the case's own additions (and `process.env` for the entry point);
  nothing assigns to `process.env`.
- Daemon pids are per case, read from the case's own pid log and killed
  by that case.
- No module-level state is mutable: the fixture's module scope holds only
  constants and functions, and so does each suite's.

`supervised-daemon` split (`supervised-daemon.test.js`,
`supervised-daemon-phases.test.js`, helpers in
`__fixtures__/supervised-daemons.js`):

- Each supervision's state and tmp dirs are `mkdtemp`s of its own, made
  and removed by `superviseDaemons`; the browser-log and decoy cases make
  and remove their own.
- The decoy case assigns `ACCELERATOR_PLAYWRIGHT_STATE_DIR` and restores
  it, as before the split, and stays in `supervised-daemon.test.js` with
  the cases it ran beside; the phases suite reads no `process.env` of that
  process. Every other env is a fresh object per fork.
- The `unhandledRejection` listener of "a body that overruns with no
  daemon wait pending…" stays in `supervised-daemon.test.js`; top-level
  describes run one after another, so it was only ever live beside its own
  describe's cases, and still is. The phases suite runs in a process of
  its own, which the listener never sees.
- Daemon pids are per case, collected and killed by that case.
- No module-level state is mutable: the fixture's module scope holds only
  constants and functions, and so does each suite's.

### Phase 2: `daemon-lifetime` split

Measured on `33b96b25` ("Split daemon-lifetime's describes into suite
files of their own"), same machine and procedure as the baseline, each
timing started at a one-minute load below 16; the suite runs started and
ended at loads of 2.7 to 12.7.

| Suite, run alone (median of 3) | Real |
|---|---|
| browser-warm-up | 19.35 s |
| supervised-daemon | 17.77 s |
| daemon | 9.96 s |
| daemon-lifetime | 9.77 s |
| daemon-test-declaration | 8.54 s |
| daemon-latest-request-record | 5.66 s |
| daemon-browser-acquisition | 4.66 s |
| the other twelve | each ≤ 0.21 s |

`daemon-lifetime` went from 19.92 s to 9.77 s; `browser-warm-up` now sets
the lane's wall time, so Phase 3 splits it as planned.

| Lane | Real / user / sys | Load before / after |
|---|---|---|
| `--test-concurrency=3` | 32.52 / 5.51 / 1.23 s | 2.7 / 13.5 |
| `--test-concurrency=19` | 19.91 / 5.74 / 1.30 s | 13.5 / 11.1 |

Both lane runs executed 231 cases, 231 passing, none skipped. The
`--test-concurrency=19` TAP is kept at
`meta/measurements/2026-12-29-PP-1107-phase-2-lane-all.tap`. Its cases of
at least 1000 ms are the same 47 as the baseline's (an empty symmetric
difference of their full names), the longest still `browser-warm-up`'s
`:86` at 14299 ms. Case identity: the sorted full case names (describe >
case) of that TAP equal the baseline's, an empty diff.

20 consecutive `mise run test:unit:design-automation` runs: 20 passed,
each with 231 cases, median 20.04 s (19.94–21.53 s), each started at a
load below 16 (2.7–10.1); none ended above 9.8. The local figure stays
near 20 s because the 16-core Mac already started every suite at once and
`browser-warm-up` (19.35 s) is now the slowest.

`jj diff` of the split: the describes and helpers moved unchanged; the
only lines of the old file not found verbatim in the four new files are
`run.js`'s path, now `'../../run.js'` from the fixture, and
`recordWarnings`, which moved out of order with its only describe into
`daemon-latest-request-record.test.js`.

The contention evidence comes from the pull request's own CI runs (D21).

### Phase 3: `browser-warm-up` split

Measured on `61b76af6` ("Split browser-warm-up's slow-first-launch
describe into a suite file"), same machine and procedure as the
baseline, each timing started at a one-minute load below 16; the suite
runs and both lane runs started and ended at loads of 2.3 to 8.1.

| Suite, run alone (median of 3) | Real |
|---|---|
| supervised-daemon | 17.77 s |
| browser-warm-up-slow-first-launch | 14.22 s |
| daemon | 9.96 s |
| daemon-lifetime | 9.78 s |
| daemon-test-declaration | 8.51 s |
| daemon-latest-request-record | 5.66 s |
| browser-warm-up | 5.22 s |
| daemon-browser-acquisition | 4.66 s |
| the other twelve | each ≤ 0.21 s |

`browser-warm-up` went from 19.35 s to 14.22 s for the slow-first-launch
suite and 5.22 s for the rest; `supervised-daemon` now sets the lane's
wall time, so Phase 4 splits it as planned.

| Lane | Real / user / sys | Load before / after |
|---|---|---|
| `--test-concurrency=3` | 33.17 / 5.78 / 1.30 s | 4.0 / 6.6 |
| `--test-concurrency=20` | 18.20 / 6.21 / 1.48 s | 6.6 / 8.1 |

Both lane runs executed 231 cases, 231 passing, none skipped. The
`--test-concurrency=20` TAP is kept at
`meta/measurements/2026-12-29-PP-1107-phase-3-lane-all.tap`. Its cases of
at least 1000 ms are the baseline's 47 plus `daemon-latest-request-record`'s
"a cold command's phases are recorded in order before its answer arrives"
at 1017 ms (565 ms in the baseline), a suite this phase did not touch; the
longest are the slow-first-launch suite's `:100` at 14615 ms and `:86` at
14495 ms. Case identity: the sorted full case names (describe > case) of
that TAP equal the baseline's, an empty diff.

20 consecutive `mise run test:unit:design-automation` runs: 20 passed,
each with 231 cases, median 18.50 s (18.29–20.72 s), each started at a
load below 16 (7.15–15.96); runs 2, 5, 12, 13, 15 and 19 ended above
16, the highest at 22.7.

`jj diff` of the split: the describe, its two single-user helpers,
`TEST_TOKEN` and `BLANK_PAGE` moved unchanged; the only lines of the old
file not found verbatim in the two new files are imports. The fixture
commit before it moved the timing constants, `atLeast` and the runtime
resolver unchanged, renaming `againstTheFakeBrowser` to
`fakeBrowserRuntime`; the constants and bounds of `:76`, `:86` and `:156`
are untouched.

The contention evidence comes from the pull request's own CI runs (D21).

### Phase 4: `supervised-daemon` split

Measured on `ffa387d9` ("Split supervised-daemon's phases describe into
a suite file"), same machine and procedure as the baseline, each timing
started at a one-minute load below 16; the suite runs started and ended
at loads of 3.0 to 14.1.

| Suite, run alone (median of 3) | Real |
|---|---|
| browser-warm-up-slow-first-launch | 14.21 s |
| supervised-daemon | 11.71 s |
| daemon | 10.23 s |
| daemon-lifetime | 9.77 s |
| daemon-test-declaration | 8.50 s |
| supervised-daemon-phases | 6.10 s |
| daemon-latest-request-record | 5.65 s |
| browser-warm-up | 5.44 s |
| daemon-browser-acquisition | 4.66 s |
| the other twelve | each ≤ 0.19 s |

`supervised-daemon` went from 17.77 s to 11.71 s for the settling and
cold-start describes and 6.10 s for the phases suite; the
slow-first-launch suite now sets the lane's wall time, so Phase 5 follows
as planned.

| Lane | Real / user / sys | Load before / after |
|---|---|---|
| `--test-concurrency=3` | 31.41 / 5.64 / 1.31 s | 8.6 / 7.3 |
| `--test-concurrency=21` | 14.41 / 5.66 / 1.36 s | 7.3 / 7.0 |

Both lane runs executed 231 cases, 231 passing, none skipped. The
`--test-concurrency=21` TAP is kept at
`meta/measurements/2026-12-29-PP-1107-phase-4-lane-all.tap`. Its cases of
at least 1000 ms are the same 47 as the baseline's (an empty symmetric
difference of their full names); the longest are the slow-first-launch
suite's `:86` at 14310 ms, `:100` at 14265 ms and `:113` at 13237 ms.
Case identity: the sorted full case names (describe > case) of that TAP
equal the baseline's, an empty diff.

20 consecutive `mise run test:unit:design-automation` runs: 20 passed,
each with 231 cases, median 14.97 s (14.83–15.16 s), each started at a
load below 16 (2.35–15.40); none ended above 12.9.

`jj diff` of the split: the describe, its two single-user helpers and
`LAUNCH_THAT_NEVER_RETURNS` moved unchanged; the only lines of the old
file not found verbatim in the two new files are imports. The fixture
commit before it moved the deadline, the case timeout, the shared
commands, `supervisedRejection` and `assertArrivedAtItsBound` unchanged,
renaming `againstTheFakeBrowser` to `supervisionAgainstTheFakeBrowser`;
the commit before that deleted the unused `IDENTITY_NEVER_HANDED_OVER`.

Burst sizing at the Phase 4 setting (every suite file at once; 21
suites), at loads of 7.0 to 7.3:

- Peak live daemons, sampling `pgrep -f '<playwright dir>/run.js daemon'`
  every 0.1 s during the `--test-concurrency=21` lane run: **61**.
- One daemon's start-up and stop, user + sys of the same `withDaemon`
  probe as after Phase 1 (median of 5): 0.07 s.
- Start-up burst: 61 × 0.07 s = 4.27 CPU-seconds; over 4 CPUs (Ubuntu)
  **1.07 s**, over 3 CPUs (macOS) **1.42 s**, against half the allowance,
  2.5 s. It stays under on each OS. Unlike after Phase 1, it would not at
  three times the per-daemon CPU, for the runners' slower cores (3.20 s
  Ubuntu, 4.27 s macOS), so the contention evidence (D3) is what settles
  it on the runners.

The contention evidence, and with it the burst under the runners' slower
cores, comes from the pull request's own CI runs (D21).

### Phase 5: the slow-first-launch suite's controllable cases

The branch was rebased onto `main@origin` `3d091160` before Phase 5 was
measured; the rebase changed no file under `skills/design/` or `tasks/`,
so the commits named in the earlier phases' notes are their pre-rebase
ids, with the same trees under those paths.

#### Mutation runs

Each mutation was applied by hand to the working copy, the case run alone
with `--test-name-pattern`, and the file restored; every mutated run
exited 1 and every restored run passed.

| Case | Mutation | Before shortening (slow-first-launch suite) | After shortening (`browser-warm-up.test.js`) |
|---|---|---|---|
| load case (`:100`) | (a) the fake's `await sleep(switches.importMs)` becomes `await payOnceAcrossProcesses('imported', switches.importMs)` | fails at the following test's `loadMs`: `{"totalMs":6,"loadMs":1,"launchMs":4,"pageSetupMs":1}` | fails at the following test's `loadMs`: `{"totalMs":5,"loadMs":2,"launchMs":2,"pageSetupMs":1}` |
| load case (`:100`) | (b) `daemon.js` stamps `playwrightLoadBegan` again after `importPlaywright` returns | fails at the warm-up's `loadMs`: `{"totalMs":12009,"loadMs":2,"launchMs":12006,"pageSetupMs":1}` | fails at the warm-up's `loadMs`: `{"totalMs":6,"loadMs":0,"launchMs":5,"pageSetupMs":1}` |
| pair case (`:113`) | (a) the fake's `payOnceAcrossProcesses('launched', …)` becomes `sleep(switches.firstLaunchMs)` | `2 !== 1`, both launches 12004 ms | `2 !== 1`, both launches 5054 ms |
| pair case (`:113`) | (b) the fake never pays its first launch (the line removed) | `0 !== 1`, launches of 2 and 9 ms | `0 !== 1`, launches of 2 ms |
| entry point (`:237`) | `warmUpReport` prints `describeColdStart({ ...coldStart, loadMs: coldStart.launchMs, launchMs: coldStart.loadMs })` | fails at `atLeast(launchMs, …)`: printed load 2004 ms, launch 2 ms | fails at `atLeast(launchMs, …)`: printed load 1004 ms, launch 2 ms |

Restored, each case passes alone: the load case in 2712 ms (was ≈14.2 s),
the pair case in 5117 ms (was ≈13.2 s), the entry point in 1110 ms (was
≈2.1 s).

The entry point's real load L, read from its printed report in five
`--test-concurrency=21` lane runs (a temporary `console.log` of the
output, not committed; loads 3.98 to 21.13): 2, 2, 3, 2 and 2 ms. The
mutation margin `1000 − 50 − L` is at least 947 ms.

`assert` calls per converted case are unchanged: the load case 2, the
pair case 1, the entry point 5. The one changed comparison is the pair
case's filter, `atLeast(launchMs, SLOW_FIRST_LAUNCH_MS)`, now
`atLeast(launchMs, SLOWER_THAN_ANY_CONTENDED_FAST_LAUNCH_MS)` (D18). No
margin changed: `PER_PROCESS_LOAD_MS`, `FOLLOWING_TEST_DEADLINE_MS`,
`SLOW_FIRST_LAUNCH_MS`, `WARM_UP_DEADLINE_MS` and
`CONTENTION_ALLOWANCE_MS` keep their values, and `:76`, `:86` and `:156`
their deadlines and bounds. `SLOWER_THAN_ANY_CONTENDED_FAST_LAUNCH_MS`
is new and used only by the pair case; `ENTRY_POINT_FIRST_LAUNCH_MS` is
used only by the entry point.

#### Measurement

Measured on `6cf0a33d` ("Shorten the entry point's first launch to what
tells it from its load"), same machine and procedure as the baseline,
each timing started at a one-minute load below 16; the suite runs and
both lane runs started and ended at loads of 3.9 to 14.2.

| Suite, run alone (median of 3) | Real |
|---|---|
| browser-warm-up-slow-first-launch | 14.21 s |
| supervised-daemon | 11.72 s |
| browser-warm-up | 11.51 s |
| daemon | 9.97 s |
| daemon-lifetime | 9.81 s |
| daemon-test-declaration | 8.51 s |
| supervised-daemon-phases | 6.11 s |
| daemon-latest-request-record | 5.69 s |
| daemon-browser-acquisition | 4.70 s |
| the other twelve | each ≤ 0.21 s |

The slow-first-launch suite holds only `:76` (margin-bound) and `:86`
(real-timing), so the loop ends: the suite that sets the lane's wall
time has no controllable case left. `browser-warm-up` went from 5.44 s
to 11.51 s rather than the plan's ≈8 s: its top-level describes run one
after another, so the two moved cases' new describes (≈2.2 s and ≈5.1 s)
add to its time instead of overlapping; it stays below the
slow-first-launch suite.

| Lane | Real / user / sys | Load before / after |
|---|---|---|
| `--test-concurrency=3` | 31.97 / 5.25 / 1.11 s | 3.9 / 4.1 |
| `--test-concurrency=21` | 14.44 / 5.70 / 1.30 s | 4.1 / 4.3 |

Both lane runs executed 231 cases, 231 passing, none skipped. The
`--test-concurrency=21` TAP is kept at
`meta/measurements/2026-12-29-PP-1107-phase-5-lane-all.tap`. As expected,
the round saves no wall time (14.41 s after Phase 4).

Its cases of at least 1000 ms in the slow-first-launch suite, the suite
that sets the wall time:

| Case | Class | `duration_ms` |
|---|---|---|
| a warm-up pays the slow first launch itself and reports it, so the following test is answered in time (`:86`) | real-timing | 14317 |
| without a warm-up, the slow first launch fails the following test in its cold start (`:76`) | margin-bound | 7002 |

Suite run alone: 14.21 s.

Case names: the sorted case names of that TAP equal the baseline's. The
sorted full names (describe > case) differ from the baseline's in
exactly the two moved cases, whose describe is now "a runner that pays
only its playwright-core load" and "a runner whose first launch only
just outlasts a contended fast one", as this phase's changes specify.
The TAP's cases of at least 1000 ms are the baseline's 47 under those
full names; the load case now takes 2129 ms, the pair case 5115 ms and
the entry point 1118 ms.

20 consecutive `mise run test:unit:design-automation` runs: 20 passed,
each with 231 cases, median 15.00 s (14.80–17.55 s), each started at a
load below 16 (7.42–15.88); runs 3, 4, 6, 15, 16, 18, 19 and 20 ended
above 16, the highest at 34.5.

The contention evidence and the final-code runs come from the pull
request's own CI runs (D21), under "The final code in CI" below.

### The idle-exit cases' budget

On 2026-12-29, pull request #374, which does not touch this code, failed
in this lane on Ubuntu: "a daemon that goes idle and exits on its own lets
the supervision settle" ended after 1091 ms with "daemon start-up failed:
the daemon exited with code 0", no `server-info.json`, and a stop record
giving `reason` `idle`, `idle_ms` 300 and 507 ms between the last activity
and the shutdown.

**Cause, reproduced on demand.** The daemon's idle budget starts as it
publishes `server-info.json`, and going idle withdraws that file. An
observer that first looks later than the budget finds a daemon that has
already stopped. With the observer looking every 1000 ms (a temporary edit
of `START_UP_POLL_MS`, 25 ms, in `supervised-daemon.js`, and of
`waitForInfo`'s 50 ms poll in `daemon.test.js`, both restored):

| Case | 300 ms budget | 2000 ms budget |
|---|---|---|
| `supervised-daemon.test.js`, "a daemon that goes idle and exits on its own lets the supervision settle" | fails with the message CI gave, after 568 ms | passes in 3042 ms |
| `daemon.test.js`, "idle timer shuts down daemon and writes server-stopped.json" | fails: `waitForInfo` never sees the file and the case reaches its 5000 ms timeout | passes in 2397 ms |

So `daemon.test.js`'s case had the same fault. Both cases now take
`IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS`, 2000 ms (D22).

**Mutation.** With `daemon.js`'s `else shutdown('idle')` replaced by
`else disarmIdleTimer()`, so that no daemon exits on idle, both cases
fail: "the daemon did not go idle within 5000ms", and "server-stopped.json
did not appear for a daemon sent no traffic within 7000ms". Restored, both
pass, in 2174 ms and 2447 ms (387 ms and 1860 ms before).

**Lane**, three `mise run test:unit:design-automation` runs each, 231
cases passing in every run:

| | Real | Load at start / end |
|---|---|---|
| 300 ms budget | 15.19, 14.98, 14.83 s; median 14.98 s | 15.08 / 12.56, 12.56 / 10.85, 10.85 / 8.67 |
| 2000 ms budget | 15.26, 15.16, 15.07 s; median 15.16 s | 15.13 / 18.14, 15.48 / 20.94, 15.87 / 16.53 |

The branch was then rebased onto `main@origin` `8de9e9a7`, which changed
nothing under `skills/design/` or in `tasks/test/unit.py`. On the rebased
code, 20 consecutive `mise run test:unit:design-automation` runs: 20
passed, each with 231 cases, median 15.14 s (14.86–16.06 s), each
started at a load below 16 (6.93–15.98); the highest load at an end was
23.66. The sorted case names equal those from before the change.

### The limits short of the allowance

On 2026-12-30, a macOS `test-unit` job of pull request #379
(163069632891) failed in this lane: "a daemon stopped during a launch that
never returns loses the connection before the deadline" passed its 6000 ms
deadline "while waiting on cold-start". The case's own code is the same
there. It waits out the daemon's 3000 ms forced exit, so its 6000 ms never
held the full allowance.

**What CI shows.** Overhead is a case's `duration_ms` less its duration in
the phase 5 quiet run, over the 48 cases that fork a daemon in a suite's
first moments and do not end at a fixed deadline.

| macOS `test-unit` jobs | Suites at once | Median overhead per job | Largest |
|---|---|---|---|
| `main`, 6 jobs | 2 | 0.03–0.38 s | 0.81 s |
| pull request #375, 6 jobs | 21 | 1.72–2.05 s | 3.21 s |
| pull request #379, job 163069632891 (failed) | 23 | 2.63 s | 3.12 s |

One Ubuntu job of #375 (162950538563) had a median of 1.16 s and a largest
of 1.71 s. The failing case took 4647 to 5488 ms of its 6000 ms in #375's
six jobs. All five macOS jobs on #375's head `f9070531` passed.

The burst sizing above expected 1.42 s on macOS after Phase 4. The runner
shows about 2.0 s for #375, inside this plan's rule of half the allowance,
2.5 s. #379, with two more suites and about 73 daemons starting together
instead of about 60, shows 2.63 s, outside it. The rule is waived for #379
(D23).

**The limits.** Each is the start-up and load
(`DAEMON_START_UP_MS`, 1000 ms; about 250 ms on a quiet machine), the fixed
wait inside it, and `CONTENTION_ALLOWANCE_MS`.

| Case | Before | After | Arithmetic |
|---|---|---|---|
| "a daemon stopped during a launch that never returns loses the connection before the deadline" | 6000 | 9000 | 1000 + 3000 forced exit + 5000 |
| "a daemon that goes idle and exits on its own lets the supervision settle", deadline | 6000 | 8000 | 1000 + 2000 idle budget + 5000 |
| the same case, its wait for the exit | 5000 | 7000 | 2000 idle budget + 5000 |
| "a warm-up whose launch never returns rejects in its cold start at its deadline, leaving no daemon" | 3000 | 6000 | 1000 + 5000 |
| the declared suite's "a command that never settles", timeout | 4000 | 7000 | 1000 + 5000, + 1000 `DIAGNOSIS_ALLOWANCE_MS` |

The idle case's wait for the exit starts once the daemon has answered, and
the idle budget runs inside it, so it was short by the same 2000 ms. The
hung command's lower bound moves with its deadline, from 3000 to 6000 ms.

Five cases of `daemon-browser-acquisition.test.js` had the same fault: a
wait of one allowance for something a fixed delay already holds back (D24).

| Case | Wait | Before | After |
|---|---|---|---|
| "a daemon stopped during a slow launch closes the browser when it arrives, and exits" | the close, then the exit | 5000, 5000 | 7000 (2000 launch), 8000 (3000 forced exit) |
| "an abandoned launch that arrives late neither replaces nor closes the next command's browser, nor touches its record" | the late close | 5000 | 8000 (3000 launch) |
| "a launch that outlasts its budget is answered as timed out, its late browser closed, and the next command launches afresh" | the late close | 5000 | 8000 (3000 launch) |
| "a load of playwright-core that outlasts its budget is answered as timed out in launch, and its attempt never launches Chromium" | the late load | 5000 | 7500 (2500 load) |
| "a daemon stopped while playwright-core loads launches no Chromium once the load ends" | the exit | 5000 | 8000 (3000 forced exit) |

**Reproduced on demand.** Each case was run alone, at loads of 15 to 47,
with a temporary delay, removed afterwards. For the first four the
supervisor hands the daemon its identity late:

| Case | Delay | Before | After | After, delayed 4500 ms |
|---|---|---|---|---|
| stopped during a launch | 3000 | fails at 6004 ms with CI's message, the forced exit 2975 ms after the launch began still due | passes, 6080 ms | passes, 7573 ms |
| goes idle and exits | 4000 | fails at 6002 ms: "the test body itself overran" | passes, 6068 ms | passes, 6614 ms |
| warm-up whose launch never returns | 3000 | fails: `start-up`, not `cold-start` | passes, 6033 ms | passes, 6032 ms |
| hung command | 3000 | fails: "passed while waiting on start-up" | passes | passes |

For the acquisition cases the event itself comes late: the fake's launch or
load by 4500 ms, or the daemon's forced exit at 5500 or 7500 ms. All five
fail before ("the daemon did not exit within 5000ms", "1 close event(s)
were not seen within 5000ms", "1 imported event(s) were not seen within
5000ms"), as does each of the first case's two waits, and all pass after.

**Mutations.** This plan recorded a mutation only for the idle case, since
it converted none of the others; the rest are new. Each case fails at its
new limit, and passes restored:

| Case | Mutation | Failure |
|---|---|---|
| stopped during a launch | `daemon.js` without its forced exit | `DaemonDeadlinePassed` at 9003 ms instead of a lost connection |
| goes idle and exits | `else shutdown('idle')` becomes `else disarmIdleTimer()` | "the daemon did not go idle within 7000ms" |
| warm-up whose launch never returns | `phaseAwaited` names a cold start `command` | the phase assertion |
| the same | the supervision never signals its daemon | "the warm-up left its daemon running within 5000ms" |
| hung command | the deadline falls after the timeout, not before | "test timed out after 7000ms" |
| slow launch, abandoned launch, launch past its budget | a late browser is not closed | "1 close event(s) were not seen" within 7000, 8000 and 8000 ms |
| both `playwright-core` load cases | an abandoned attempt launches anyway | the `launch` count |
| stopped while `playwright-core` loads | `daemon.js` without its forced exit | the case times out: the daemon never exits |

**Limits still short, left as they are.** None is a test's own wait with a
fixed wait of a second or more inside it:

- By 250 to 550 ms, for the start-up: `withDaemon`'s and `daemon.test.js`'s
  waits for `server-info.json`, `WARM_UP_DEADLINE_MS`, and the eight
  `daemon.test.js` cases with a 5000 ms timeout, whose clean-up pauses for
  300 ms. `withDaemon`'s has the least room of the measured ones, about
  1.9 s at #379's overhead.
- Budgets that start once the daemon is up: the idle budgets of 2000 to
  4000 ms (D1, D22), the 1000 ms acquisition budget, the 4000 ms budget of
  the wedged page setup, and the 3000 ms wall-clock backstop.
- Fake delays that a signal must beat: launches and loads of 1500 to
  2000 ms and an evaluation of 4000 ms. Where the daemon is stopped during
  one, its 3000 ms forced exit must also outlast it, by 1000 ms for the
  slow launch and 1500 ms for the load.
- `daemon.test.js`: the fixed 2000 ms sleep for the stop record, and the
  2000 ms and 1500 ms the launch-timeout case leaves to a load.
- `DIAGNOSIS_ALLOWANCE_MS`, 1000 ms, a production value.

**Lane**, three `mise run test:unit:design-automation` runs each, 231
cases passing in every run:

| | Real | Load at start / end |
|---|---|---|
| before (`f9070531`) | 15.26, 15.62, 15.46 s; median 15.46 s | 15.94 / 16.06, 15.16 / 15.73, 15.73 / 15.38 |
| after | 16.66, 15.84, 15.87 s; median 15.87 s | 15.90 / 22.34, 14.97 / 31.95, 15.84 / 32.61 |

`browser-warm-up.test.js`, whose top-level describes run one after another,
now takes about 14.7 s, its warm-up case 3 s more, and passes the
slow-first-launch suite's 14.3 to 14.4 s as the suite that sets the lane's
wall time. Its three controllable cases are the ones Phase 5 shortened.

On the final code, 20 consecutive `mise run test:unit:design-automation`
runs: 20 passed, each with 231 cases, median 15.54 s
(15.11–16.57 s), each started at a load below 16
(9.17–15.83); the highest load at an end was
43.01.

### The final code in CI

Run 52717142161, on the pull request's head `229469e1`, taken before the
rebase onto pull request #394. The rebase changed no file of the lane: in
`tasks/test/unit.py` it only brings `--frozen` to three other lanes.

Ten `test-unit` jobs ran, five per OS, and all ten passed. In each,
`test:unit:design-automation` ran 231 cases: 231 passed, none skipped.

| Attempt | Job | OS | Speed class (single-core) | Lane | Median overhead | "stopped during a launch", of 9000 ms |
|---|---|---|---|---|---|---|
| 1 | 163153518189 | Ubuntu | slow (0.0958 s) | 18.91 s | 1.40 s | 4628 ms |
| 2 | 163178334535 | Ubuntu | fast (0.0739 s) | 18.52 s | 1.21 s | 4299 ms |
| 3 | 163189288414 | Ubuntu | slow (0.0893 s) | 19.25 s | 1.54 s | 4752 ms |
| 4 | 163200415903 | Ubuntu | fast (0.0710 s) | 19.25 s | 1.36 s | 4793 ms |
| 15 | 163361933019 | Ubuntu | fast (0.0575 s) | 18.61 s | 1.35 s | 4254 ms |
| 8 | 163253082784 | macOS | uncalibrated | 20.89 s | 1.95 s | 5216 ms |
| 10 | 163279016531 | macOS | uncalibrated | 22.51 s | 3.34 s | 6764 ms |
| 12 | 163306270312 | macOS | uncalibrated | 23.29 s | 3.73 s | 7391 ms |
| 13 | 163321834034 | macOS | uncalibrated | 19.81 s | 2.29 s | 5605 ms |
| 15 | 163361851716 | macOS | uncalibrated | 18.89 s | 2.00 s | 5395 ms |

The attempt is the one that lists the job; attempt 15's Ubuntu job started
at 10:49 UTC and was carried over. The other ten macOS jobs (163153518294,
163178415407, 163189290646, 163200418142, 163211472097, 163219815727,
163242005765, 163270293374, 163297087465 and 163341682664) were cancelled
with no runner and no step run, so none is a failure.

**Comparison**, through `measure:compare-ci` with the baseline runs above:

| Stratum | Baseline median | Final code median (range) | Jobs |
|---|---|---|---|
| Ubuntu, fast class | 41.52 s | 18.61 s (18.52–19.25) | 3 |
| Ubuntu, slow class | 43.92 s | 19.08 s (18.91–19.25) | 2 |
| macOS, 3 CPUs | 52.19 s | 20.89 s (18.89–23.29) | 5 |

The fast-class median is under 21.5 s, but it rests on three jobs and the
criterion asks for five, so it stays open. The tool gives the Ubuntu set
the verdict "too few runs". It rejects the macOS set for slower times in
other tasks and for the end-to-end lane that got no runner, not for this
lane.

**The burst is over this plan's rule in two macOS jobs.** Overhead is
counted as under "The limits short of the allowance", over 48 cases; the
same count gives 1.73 to 2.06 s for five of #375's earlier macOS jobs, as
recorded there. The rule asks for a median under half the allowance, 2.5 s.
Attempts 10 and 12 have 3.34 s and 3.73 s, and the waiver in D23 names only
pull request #379. In both, "a daemon stopped during a launch that never
returns" took longer than its old 6000 ms limit, so it would have failed
without the raise. The largest overhead of a case whose limit did not
change is 4.52 s, which leaves `withDaemon`'s 5000 ms wait about 0.2 s once
the quiet start-up of 0.25 s is counted.
Nothing failed. The user's decision is D25.

### The remaining limits short of the allowance

2026-12-30: the user decided to raise the last short limits too and to
accept the start-up delay in this pull request (D25). This replaces
"Limits still short, left as they are" above. The two macOS jobs that led
to it are 163279016531 and 163306270312, with median overheads of 3.34 s
and 3.73 s and a largest single one of 4.52 s.

Each limit is what D23 and D24 make it: 1000 ms start-up where a start-up is
inside it, any fixed wait, and the 5000 ms allowance. Counting the quiet
start-up of about 0.25 s, `withDaemon`'s wait had about 0.2 s of room at the
largest overhead, and has about 1.2 s now.

| Limit | Before | After | Arithmetic |
|---|---|---|---|
| `withDaemon`'s wait for `server-info.json`, and the orphaned daemon's | 5000 | 6000 | 1000 + 5000 |
| `daemon.test.js`'s wait for `server-info.json` | 5000 | 6000 | 1000 + 5000 |
| `daemon.test.js`, eight cases' timeout | 5000 | 11300 | 6000 + 5000 for the exchange + 300 clean-up pause |
| `daemon.test.js`, four other cases' timeout | 8000 | 11300 | the same |
| `daemon.test.js`, the launch-timeout case's timeout | 8000 | 23600 | two daemons at 11300 + 1000 load |
| the same case: time for the default launch to begin | 2000 | 5000 | 5000 |
| the same case: acquisition budget | 2500 | 6000 | 1000 load + 5000 |
| `daemon-stop`: the stop record | a 2000 sleep | a wait of up to 5000 | 5000 |
| `WARM_UP_DEADLINE_MS` | 18000 | 19000 | 1000 + 1000 load + 12000 launch + 5000 |
| "a cold command reports one cold start", deadline | 6000 | 6300 | 1000 + 300 launch + 5000 |
| "a command whose browser acquisition timed out", deadline | 6000 | 6500 | 1000 + 500 budget + 5000 |
| idle budgets of `daemon-lifetime` and the two idle-exit cases | 2000 to 4000 | 5000 | 5000 |
| acquisition budget of the acquisition suite | 1000 | 5000 | 5000 |
| acquisition budget of the wedged page setup in `daemon-lifetime` | 4000 | 5000 | 5000 |
| wall-clock backstop where an ordinary command runs under it (3 cases) | 3000 | 5000 | 3000 injected + 2000 production grace |
| the evaluation a stop signal must beat | 4000 | 5000 | 5000 |

Waits built on these follow: a command or launch that must outlast a budget
is 1500 or 2000 ms longer than it, and the supervised idle case's deadline
is 11000 ms (6000 + 5000). No limit is shortened, and no production default
changes.

**Left as they are:**

- "a daemon stopped during a slow launch" (2000 ms launch) and "a daemon
  stopped while playwright-core loads" (1500 ms load). The signal must come
  before the launch or load ends, and that must end before the daemon's
  forced exit, 3000 ms after the signal. That 3000 ms is a production value,
  so neither side can have the whole allowance.
- `DIAGNOSIS_ALLOWANCE_MS`, 1000 ms, a production value.
- The 1500 or 2000 ms by which a late launch or load outlasts its budget.
  If the next command takes longer than that, the case checks less but does
  not fail.

**A 7500 ms allowance was tried and dropped.** Half of 7500 ms is more than
3.73 s, so the rule would have held again. The constant is shared, but
passing cases wait it out: the slow first launch holds it twice. Every case
passed, but the lane went from 16.16 s to 20.63 s, and the case "a warm-up
pays the slow first launch itself" from 14.4 s to 19.4 s. Five seconds more
would also put the fast-class Ubuntu median of 18.61 s over the 21.5 s
criterion. It also blunts a test: with a supervision changed to wait for its
daemon's death, "a daemon wedged in its shutdown neither delays the deadline
nor survives it" passes at 7500 ms, and fails at 5000 ms ("the rejection
arrived after 11054ms, expected about 6000ms"), because the production kill
comes 5000 ms after the deadline.

**Reproduced on demand**, each case with a temporary delay, removed
afterwards:

| Case | Delay | Before | After |
|---|---|---|---|
| a `withDaemon` case | identity 5000 ms late | "server-info.json did not appear within 5000ms" | passes |
| the orphaned daemon | identity 5000 ms late | "server-info.json did not appear within 5000ms" | passes |
| seven `daemon.test.js` cases | identity 4800 ms late | "test timed out after 5000ms" | pass |
| the other `daemon.test.js` cases with a browser | identity 5000 ms late | "server-info.json did not appear within 5000ms" | pass |
| `daemon-stop` | stop record 2500 ms late | "server-stopped.json should exist" | passes |
| the launch-timeout case | load 2000 ms longer; default load 3000 ms | no launch recorded; 177998 is below 179000 | passes both |
| the slow first launch's warm-up | identity 5000 ms late | "daemon deadline of 18000ms passed while waiting on cold-start" | passes |
| the two supervised cold starts | identity 5700 ms late | "daemon deadline of 6000ms passed" | pass |
| six idle cases of `daemon-lifetime`, and the supervised one | first request 3500 ms late | connection refused, or the command never starts | pass |
| five acquisition cases | each fast launch takes 1500 ms | `browser-acquisition-timeout` | pass |
| the three wall-clock cases | each trivial evaluation takes 3500 ms | the daemon has stopped | pass |
| the wedged page setup | launch takes 4300 ms | stage `launch`, not `page-setup` | passes |
| the interrupted request | signal 4300 ms late | no request in flight | passes |

**A daemon that never starts** fails for that reason: with its identity never
handed over, a `withDaemon` case and three `daemon.test.js` cases report
"server-info.json did not appear within 6000ms". Before, the 5000 ms cases
of `daemon.test.js` said only "test timed out after 5000ms".

**Mutations.** Each case below fails at its new limits, and passes restored:

| Mutation of `daemon.js` | Cases that fail |
|---|---|
| no daemon exits on idle | the eight idle cases of `daemon-lifetime`, and both idle-exit cases |
| the idle timer ignores requests in flight | the five cases whose command or launch outlasts the budget |
| no stop record | `daemon-stop` |
| a late browser is not closed | the slow, abandoned and over-budget launches |
| a wedged browser is not closed | the wedged page setup of the acquisition suite |
| an abandoned attempt launches anyway | both `playwright-core` load cases |
| the acquisition budget is not cleared | the fast cold start |
| the wall clock starts with the request | the over-budget launch, and `daemon-lifetime`'s wedged page setup |
| no backstop | "a command that ignores its timeout" |
| a settled operation is recorded again | "the backstop's answer is the one recorded" |
| the launch gets the whole budget | the launch-timeout case (7000, expected at most 6000) |

**Time.** The lane's wall time is unchanged. Three runs of each, alternated
and started at loads of 5.8 to 15.5: 15.28, 15.12 and 15.83 s before (median
15.28 s), 15.03, 16.65 and 15.45 s after (median 15.45 s). Five runs in a row
on the final code passed, 231 cases each, on a busier machine: 16.99, 19.06,
19.73, 17.28 and 16.80 s. Suites run alone: `daemon-lifetime` 12.5 s,
`daemon` 11.6 s, `daemon-latest-request-record` 7.8 s,
`daemon-browser-acquisition` 7.3 s, `supervised-daemon` 12.0 s, all below
`browser-warm-up`'s 14.6 s.

The ten CI jobs above ran before these limits were raised, so the
final-code criterion is open again.

## References

- Work item: `meta/work/PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites.md`
- Research: `meta/research/codebase/2026-12-29-PP-1107-design-automation-unit-suite-real-waits.md`
- PP-1080 plan: `meta/plans/2026-12-27-draft-adaz61-design-automation-daemon-macos-timeouts.md`
- Lane: `tasks/test/unit.py:131-177`; argv tests: `tests/unit/tasks/test_cargo_and_node_lanes.py:583-662`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Count `DEADLINE_MS` and the idle budgets as margins

2026-12-29: the user decided that `supervised-daemon.test.js`'s
`DEADLINE_MS` and `daemon-lifetime.test.js`'s idle budgets count as
margins; they are not shortened.

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the loose reading, under which neither names the
  allowance and about a dozen more cases are controllable
- **Why**: each is the only guard on a phase completing under contention.
- **Cost**: a few seconds stay in suites that no longer set the lane's
  wall time once split.
- **Enforced at**: `meta/work/PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites.md` — `` `DEADLINE_MS` and `daemon-lifetime.test.js`'s idle budgets count as ``
- **Pinned by**: none: a classification record

### D2: Convert only `browser-warm-up`'s three controllable cases

2026-12-29: the coordinator decided to convert only `browser-warm-up`'s
three controllable cases; the other controllable cases stay on real time,
since splitting reaches the goal.

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a further phase or item converting the off-path
  controllable cases for their own sake
- **Why**: PP-1107's Requirement 4 converts only in the suite that sets
  the lane's wall time; after the splits that is the slow-first-launch
  suite.
- **Cost**: per-suite local time stays where it is for `daemon-lifetime`,
  `supervised-daemon`, `daemon` and `daemon-test-declaration`.
- **Enforced at**: `meta/work/PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites.md` — `` `browser-warm-up.test.js`'s three controllable cases; the other ``
- **Pinned by**: none: a scope record

### D3: Watch the larger start-up burst in CI as a risk

2026-12-29: the coordinator decided that about 70 daemons starting
together is a risk to watch in CI, recorded as such.

- **Decided in**: plan
- **Status**: active
- **Alternatives**: cap the concurrency below the suite count up front
- **Why**: the suites mostly sleep; the burst sizing, the per-phase
  contention evidence, the final-code runs and the post-merge observation
  test it, and a margin-bound failure reverts the phase.
- **Cost**: a contention flake may surface only in CI, after a phase lands.
- **Enforced at**: `meta/work/PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites.md` — `together is a risk to watch in CI, recorded as such rather than`
- **Pinned by**: none: a risk record

### D4: The suite floor rises with each split; the case floor stays

2026-12-29: the user decided that "the floors stay as they are" means
"are not weakened": `_EXPECTED_DESIGN_AUTOMATION_SUITES` rises with each
split (17 → 21) and the case floor stays at 231.

- **Decided in**: plan
- **Status**: active
- **Alternatives**: leave the suite floor at 17
- **Why**: a split file that goes missing must fail the lane.
- **Cost**: every split edits the floor in the same change.
- **Enforced at**: `meta/work/PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites.md` — `split (17 → 21) and the case floor stays at 231.`
- **Pinned by**: `tests/unit/tasks/test_cargo_and_node_lanes.py::test_the_unit_design_automation_suite_floor_counts_every_suite_file`

### D5: The suite floor equals the number of suite files

2026-12-29: the user decided to add
`test_the_unit_design_automation_suite_floor_counts_every_suite_in_the_tree`
(the suite floor equals the number of suite files).

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep only the refusal test, which pins the behaviour
  but not the value
- **Why**: raising the floor at each split then has a red step, and
  nothing else pins its value.
- **Cost**: the floor's convention changes from "at least, bumped by
  hand" to "equal to the suites in the tree": adding a suite file means
  bumping the floor in the same change.
- **Enforced at**: `meta/work/PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites.md` — `so the suite floor equals the number of suite files in the tree.`
- **Pinned by**: `tests/unit/tasks/test_cargo_and_node_lanes.py::test_the_unit_design_automation_suite_floor_counts_every_suite_file`

### D6: Start every suite file the lane discovers at once

The lane passes `--test-concurrency` equal to the number of suite files it
discovers, computed from the discovered list rather than written down.

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - node's default, `os.availableParallelism() - 1` (3 on Ubuntu, 2 on
    macOS)
  - a literal or a fixed cap
- **Why**: the lane's wall time becomes its slowest suite's; a count taken
  from the discovered list follows every split without an edit.
- **Cost**: every suite's daemons start within the first second, a larger
  burst on 3–4 CPU runners (D3).
- **Enforced at**: `tasks/test/unit.py` — `def _starting_every_suite_at_once(suites: Sequence[Path]) -> str:`
- **Pinned by**:
  - `tests/unit/tasks/test_cargo_and_node_lanes.py::test_a_design_automation_lane_runs_its_command_with_its_runner_options`
  - `tests/unit/tasks/test_cargo_and_node_lanes.py::test_a_design_automation_filter_comes_before_the_first_suite`
  - `tests/unit/tasks/test_cargo_and_node_lanes.py::test_the_unit_design_automation_lane_starts_every_discovered_suite_at_once`

### D7: Split `daemon-lifetime`'s last two describes into suite files

- **Decided in**: plan
- **Status**: active
- **Alternatives**: nest the file's describes under one concurrent
  `describe`
- **Why**: each file runs in its own process, so the moved describes share
  no process state with the rest, keep their full case names, and run in
  parallel at the lane's per-file concurrency.
- **Cost**: two more suite files, and the floor rises with them (D4).
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-latest-request-record.test.js` — `describe('the record of the latest request', { concurrency: true }, () => {`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-browser-acquisition.test.js` — `describe('a bounded browser acquisition', { concurrency: true }, () => {`
- **Pinned by**: `tests/unit/tasks/test_cargo_and_node_lanes.py::test_the_unit_design_automation_suite_floor_counts_every_suite_file`

### D8: The forked-daemon fixture exports only what the suites import

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: export `forkedDaemon`, `post` and the other request
  helpers too, as the plan's list of the fixture's contents reads
- **Why**: no suite calls them; they are how `withDaemon` forks and talks
  to its daemon, so they stay private to the fixture, and every export has
  at least two importers.
- **Cost**: a suite that later needs one directly exports it first.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/forked-daemon.js` — `function forkedDaemon(stateDir, idleMs, extraEnv) {`
- **Pinned by**: none: a module boundary

### D9: The fixture and `daemon-lifetime` each keep their own token

- **Decided in**: plan
- **Status**: active
- **Alternatives**: export the token from the fixture
- **Why**: the fixture's token is the one `withDaemon` hands its daemon
  and sends; `daemon-lifetime`'s parent-gone case hands its own daemon a
  token through its forking parent and never sends one, so neither depends
  on the other's.
- **Cost**: the same literal appears in two files.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/forked-daemon.js` — `const TEST_TOKEN = 'lifetimetokenlifetimetokenlifet0';`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js` — `const TEST_TOKEN = 'lifetimetokenlifetimetokenlifet0';`
- **Pinned by**: none

### D10: Keep the suite-floor test's name past the line width

- **Decided in**: implementation
- **Status**: superseded by D11
- **Alternatives**:
  - shorten the name to fit 80 columns
  - give the test a parameter it does not need so its signature wraps
- **Why**: the user's decision names the test, and the plan and its log
  pin it by that name; a bare `def` line with no parameters cannot wrap.
- **Cost**: one `# noqa: E501` on the test's signature.
- **Enforced at**: `tests/unit/tasks/test_cargo_and_node_lanes.py` — `suite_floor_counts_every_suite_in_the_tree():  # noqa: E501`
- **Pinned by**: none: a lint exemption

### D11: Shorten the suite-floor test's name to fit the line width

2026-12-29: the coordinator decided not to introduce the codebase's first
`# noqa: E501`: the suite-floor test is renamed
`test_the_unit_design_automation_suite_floor_counts_every_suite_file`, its
signature fits 80 columns, and the fix is folded into the commit that
added the test, so every commit passes ruff on its own.

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D10
- **Alternatives**: keep the user's name with a `# noqa: E501` (D10)
- **Why**: no line in the codebase is exempt from the line width; the
  shorter name keeps the meaning, the floor counting every suite file.
- **Cost**: the user's decision in D5 and in the work item names the test
  by its earlier name.
- **Enforced at**: `tests/unit/tasks/test_cargo_and_node_lanes.py` — `def test_the_unit_design_automation_suite_floor_counts_every_suite_file():`
- **Pinned by**: none: a naming record

### D12: The warm-up fixture holds the timing chain and the runtime resolver

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - repeat the timing constants in each warm-up suite
  - move `onARunnerWhoseFirstLaunchIsSlow` and `followingTest` into the
    fixture now
- **Why**: both warm-up suites time their cases by the same chain of
  constants and tell a slow launch by the same tolerance; the helpers with
  one user stay with their describe until a second user needs them.
- **Cost**: the derived constants are read in a file apart from the cases
  they bound; `DAEMON_START_UP_MS` stays private to the fixture, since no
  suite reads it.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/warm-up-runner.js` — `export function fakeBrowserRuntime(env) {`
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/warm-up-runner.js` — `export const CASE_TIMEOUT_MS = WARM_UP_DEADLINE_MS + FOLLOWING_TEST_DEADLINE_MS + 2 * CONTENTION_ALLOWANCE_MS;`
- **Pinned by**: none: a module boundary

### D13: Split `browser-warm-up`'s slow-first-launch describe into a suite file

- **Decided in**: plan
- **Status**: active
- **Alternatives**: nest the file's describes under one concurrent
  `describe`
- **Why**: each file runs in its own process, so the moved describe shares
  no process state with the rest, keeps its full case names, and runs in
  parallel at the lane's per-file concurrency; the slow first launch no
  longer waits on the other describes.
- **Cost**: one more suite file, and the floor rises with it (D4).
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up-slow-first-launch.test.js` — `describe('a runner whose first Chromium launch is slow', { concurrency: true }, () => {`
- **Pinned by**: `tests/unit/tasks/test_cargo_and_node_lanes.py::test_the_unit_design_automation_suite_floor_counts_every_suite_file`

### D14: The supervised-daemons fixture holds the deadline, the supervision and its shared commands

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - repeat the deadline, the supervision options and the commands in each
    supervised-daemon suite
  - move `LAUNCH_THAT_NEVER_RETURNS`, `withReplyWithholdingRelay` and
    `untilAnswered` into the fixture too
- **Why**: both supervised-daemon suites supervise against the same fake
  browser under the same deadline, judge a rejection's arrival by the same
  bound and send the same warm-up, status and never-settling commands; what
  only the phases describe uses stays with it.
- **Cost**: the deadline and the commands are read in a file apart from the
  cases they drive; `TEST_TOKEN` stays private to the fixture, since only
  the supervision options read it.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/supervised-daemons.js` — `export function supervisionAgainstTheFakeBrowser(options = {}) {`
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/supervised-daemons.js` — `export const DEADLINE_MS = 6000;`
- **Pinned by**: none: a module boundary

### D15: Split `supervised-daemon`'s phases describe into a suite file

- **Decided in**: plan
- **Status**: active
- **Alternatives**: nest the file's describes under one concurrent
  `describe`
- **Why**: each file runs in its own process, so the moved describe shares
  no process state with the rest, keeps its full case names, and runs in
  parallel at the lane's per-file concurrency; the process-wide
  `unhandledRejection` listener stays beside only the cases it ran beside
  before.
- **Cost**: one more suite file, and the floor rises with it (D4).
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-phases.test.js` — `describe('a supervised daemon wait that does not complete names its phase', { concurrency: true }, () => {`
- **Pinned by**: `tests/unit/tasks/test_cargo_and_node_lanes.py::test_the_unit_design_automation_suite_floor_counts_every_suite_file`

### D16: The warm-up fixture owns every runner's marker dir and the following test

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - give each new runner its own marker-dir helper in the suite that uses
    it
  - keep `followingTest` in the slow-first-launch suite and repeat it in
    `browser-warm-up.test.js`
- **Why**: the three runners differ only in their first launch and their
  load, so one `onARunner` makes and removes the marker dir for all of
  them; `followingTest` gains its second suite when the load case moves.
- **Cost**: `onARunner` stays private, so a runner with other delays is a
  new named wrapper in the fixture.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/warm-up-runner.js` — `async function onARunner({ firstLaunchMs, importMs }, exercise) {`
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/warm-up-runner.js` — `export async function followingTest(resolveRuntime) {`
- **Pinned by**: none: a module boundary

### D17: Run the load case on a runner that pays only its playwright-core load

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep it on the runner whose first launch is slow
- **Why**: the case asserts only on each daemon's load, so the 12 s first
  launch it waited through is incidental; with no first launch, a broken
  per-process load still fails it.
- **Cost**: the case no longer runs beside a slow first launch, so it no
  longer shows that the warm-up's slow launch leaves the following
  daemon's load in place; the warm-up case beside it still shows the
  launch is paid once.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/warm-up-runner.js` — `export function onARunnerThatPaysOnlyItsLoad(exercise) {`
  - `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js` — `describe('a runner that pays only its playwright-core load', { concurrency: true }, () => {`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js::a warm-up does not spare the following test its own daemon's load of playwright-core`

### D18: Tell the once-paid first launch from a contended fast one by the allowance alone

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the 12 s `SLOW_FIRST_LAUNCH_MS`, sized to outlast
  the following test's deadline, which this case never runs
- **Why**: the case need only tell the one slow launch from a fast launch
  delayed by contention, so its first launch need only exceed
  `CONTENTION_ALLOWANCE_MS` by the timer's granularity; no margin loses
  any of its allowance, and the load it no longer pays was incidental.
- **Cost**: a fast launch contended past 5 s would count as slow and fail
  the case, the same allowance every other bound in these suites trusts.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/warm-up-runner.js` — `export const SLOWER_THAN_ANY_CONTENDED_FAST_LAUNCH_MS = CONTENTION_ALLOWANCE_MS + TIMER_GRANULARITY_MS;`
  - `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js` — `describe('a runner whose first launch only just outlasts a contended fast one', { concurrency: true }, () => {`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js::the fake runner pays its slow first launch once, even when two daemons launch together`

### D19: `browser-warm-up.test.js` and the fixture each keep their own token

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: export the token from the fixture
- **Why**: as with D9: the fixture's token is the one `followingTest`
  hands its supervision; the pair case supervises its own daemons, so
  neither depends on the other's.
- **Cost**: the same literal appears in two files.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/warm-up-runner.js` — `const TEST_TOKEN = 'warmuptestwarmuptestwarmuptest00';`
  - `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js` — `const TEST_TOKEN = 'warmuptestwarmuptestwarmuptest00';`
- **Pinned by**: none

### D20: The entry point's first launch need only outlast its load

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep `ENTRY_POINT_FIRST_LAUNCH_MS` at 2000 ms
- **Why**: the case tells the printed launch from the printed load, so the
  first launch need only stay clear of a load the case pins at no fake
  delay; 1000 ms leaves a mutation margin of `1000 − 50 − L`, L being the
  real load under the full-concurrency lane, recorded in the notes.
- **Cost**: a real load of 950 ms or more would let a swapped launch and
  load pass the case.
- **Enforced at**: `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js` — `const ENTRY_POINT_FIRST_LAUNCH_MS = 1000;`
- **Pinned by**: `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js::warms up against the runtime trees, prints its cold start, exits 0 and leaves no daemon`

### D21: The pull request's own CI runs are the contention evidence

2026-12-29: the user decided that the CI-evidence criteria (Phase 1's "at
least 2 `test-unit` jobs per OS" on the flag's commit, and the burst check
under the runners' slower cores, D3) read as "at least 2 `test-unit` jobs
per OS on the pull request's head, which contains the flag"; the pull
request's own CI runs supply the evidence for the concurrency and the
burst, and the pull request does not merge if they show trouble.

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: push each phase's commit on its own and take 2 jobs per
  OS on each, as the criteria first read
- **Why**: nothing was pushed until every phase was done, and the head
  carries the flag and the largest burst together, so its jobs test both.
- **Cost**: a failure on the head no longer names the phase that caused
  it; a revert is chosen by reading the failing case's suite.
- **Enforced at**: `meta/work/PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites.md` — `- 2026-12-29: the user decided that the CI-evidence criteria`
- **Pinned by**: none: a criteria record

### D22: Give the idle-exit cases an idle budget that outlasts a contended start-up

2026-12-30: the user decided to fix the unstable idle-exit case in this
pull request, with an idle budget of about 2 seconds, as similar tests
already use.

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: fix it in a pull request of its own; or keep 300 ms and
  retry the case
- **Why**: the budget runs from the daemon publishing itself, so it is the
  only guard on the observer seeing the start-up and sending the first
  command. 300 ms left too little for a contended runner, and this plan
  raises the start-up burst. `daemon.test.js`'s idle case had the same
  fault, so it takes the same budget; its fixed 1500 ms sleep would now end
  before the daemon goes idle, so it waits for the stop record instead, and
  its timeout rises from 5 s to 30 s to leave room for that wait.
- **Cost**: about 1.8 s and 0.6 s more for the two cases, neither in the
  suite that sets the lane's wall time. An observer more than 2 s late
  still fails them. In the supervised case the budget also comes out of the
  unchanged 5 s wait for the exit and `DEADLINE_MS`.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/test-timing.js` — `export const IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS = CONTENTION_ALLOWANCE_MS;` (2000 ms until D25)
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon.test.js` — `ACCELERATOR_PLAYWRIGHT_IDLE_MS: String(IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS),`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon.test.js` — `ACCELERATOR_PLAYWRIGHT_IDLE_MS: String(IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS),`
- **Pinned by**:
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon.test.js::a daemon that goes idle and exits on its own lets the supervision settle`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon.test.js::idle timer shuts down daemon and writes server-stopped.json`

### D23: Raise the four short start-up limits, and cap nothing

2026-12-30: the user decided to raise the limits of the four cases that
lack the full contention allowance, and to add no concurrency cap on any
platform.

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - start at most 4 suite files at once on macOS, or everywhere
  - leave the limits, and re-run a job that fails
- **Why**: in #375's six macOS jobs the burst added a median of 1.72 to
  2.05 s to each start-up, 3.21 s at most, against 0.03 to 0.38 s on
  `main`; in #379's job 163069632891 it added 2.63 s and failed a case
  whose 6000 ms holds a 3000 ms forced exit. The allowance covers that
  overhead wherever a limit holds it in full. The fault is the limits that
  did not, on every platform, and it can be reproduced on one quiet
  machine.
- **Waiver**: this plan's rule that the burst stays under half the
  allowance, 2.5 s, is waived for pull request #379, which measured 2.63 s.
- **Fallback**: `--test-concurrency=4` on macOS, if another start-up
  failure appears in this lane or a later change adds another suite that
  forks daemons.
- **Cost**: 3 s more in each of the two cases that wait out their deadline.
  The burst itself is no smaller, so each further suite that forks daemons
  takes more of every limit.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/test-timing.js` — `export const DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS = DAEMON_START_UP_MS + CONTENTION_ALLOWANCE_MS;`
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-phases.test.js` — `const deadlineMs = DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + DAEMON_FORCED_EXIT_MS;`
  - `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon.test.js` — `deadlineMs: DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS,`
  - `skills/design/inventory-design/scripts/playwright/lib/browser-warm-up.test.js` — `const deadlineMs = DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS;`
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/daemon-test-declaration/suite.js` — `const HUNG_COMMAND_TIMEOUT_MS = DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + DIAGNOSIS_ALLOWANCE_MS;`
- **Pinned by**: none: a limit that is too short fails only under
  contention

### D24: Add the fixed wait to the acquisition suite's allowances too

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: leave them, since they start once the daemon is up and
  had 2 to 4 s of room
- **Why**: they have the fault D23 corrects, a fixed wait paid out of the
  allowance, and a longer wait costs nothing when the case passes.
- **Cost**: when one of these cases fails, it takes 2 to 3 s longer to say
  so.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/forked-daemon.js` — `browserEventsSeen: (event, count, { dueWithinMs = 0 } = {}) =>`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-browser-acquisition.test.js` — `await daemon.exited(DAEMON_FORCED_EXIT_MS + CONTENTION_ALLOWANCE_MS);`
- **Pinned by**: none: as D23

### D25: Raise the remaining short limits, and make the burst rule a warning

2026-12-30: the user decided to raise the last short limits as well and to
accept the start-up delay in pull request #375, with no cap on parallel
files. The rule of half the allowance, 2.5 s, becomes a warning. A real
start-up failure is the reason to act, and the cap of 4 files at once on
macOS stays the recorded fallback.

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - cap the lane at 4 files at once on macOS now
  - waive the rule and leave the limits
  - raise `CONTENTION_ALLOWANCE_MS` to 7500 ms: tried, and dropped because
    passing cases wait it out and one case stops catching its fault
- **Why**: two of #375's five macOS jobs had median overheads of 3.34 s
  (163279016531) and 3.73 s (163306270312). Both passed, and the limits D23
  raised held.
- **Changes**: D22's idle budget of about 2 seconds becomes 5000 ms, and the
  idle budgets that D1 counts as margins rise with it.
- **Cost**: the touched suites take 2 to 3 s longer run alone, none of them
  the suite that sets the lane's wall time.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/test-timing.js` — `export const IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS = CONTENTION_ALLOWANCE_MS;`
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/forked-daemon.js` — `export const WALL_CLOCK_SPARING_A_CONTENDED_COMMAND_MS = CONTENTION_ALLOWANCE_MS - WALL_CLOCK_GRACE_MS;`
  - `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/warm-up-runner.js` — `DAEMON_START_UP_MS + PER_PROCESS_LOAD_MS + SLOW_FIRST_LAUNCH_MS + CONTENTION_ALLOWANCE_MS;`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon.test.js` — `DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + CONTENTION_ALLOWANCE_MS + CLEAN_UP_PAUSE_MS;`
  - `skills/design/inventory-design/scripts/playwright/lib/daemon-browser-acquisition.test.js` — `const budget = CONTENTION_ALLOWANCE_MS;`
- **Pinned by**: none: as D23
