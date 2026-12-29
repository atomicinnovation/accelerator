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
last_updated: "2026-12-29T18:13:45+00:00"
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
OS on the phase's commit, recorded with run IDs; a job failing in another
lane is recorded and replaced. A failure of a margin-bound case reverts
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
and the phase's contention evidence. If a run fails in this lane, search
between the suite count and today's default of 3, bisecting; a setting
passes only with the same 20 local runs and CI evidence, and the boundary is
pinned by a recorded failing run at the value just above the one kept. A
kept cap ends the loop here: Phases 2–5 are re-planned against it. A kept value below the suite count replaces
`_starting_every_suite_at_once` with a module constant named for its
constraint beside `_EXPECTED_DESIGN_AUTOMATION_SUITES`, test first.

### Success Criteria:

#### Automated Verification:

- [ ] The argv tests fail before the flag and pass after:
      `mise run test:unit:tasks --filter design_automation`
- [ ] The lane passes with 231 cases: `mise run test:unit:design-automation`
- [ ] 20 consecutive local lane runs pass
- [ ] `mise run build-system:check` exits 0

#### Manual Verification:

- [ ] The contention evidence (≥2 CI `test-unit` jobs per OS) passes
- [ ] Baseline, after-Phase-1 measurement and burst sizing are recorded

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
  `test_the_unit_design_automation_suite_floor_counts_every_suite_in_the_tree`
  (`unit._EXPECTED_DESIGN_AUTOMATION_SUITES == len(_UNIT_SUITES)`), which
  goes red at the split.
- `tasks/test/unit.py`: `_EXPECTED_DESIGN_AUTOMATION_SUITES` 17 → 19.

Shared-state list ("Verification notes → Shared state"): each `withDaemon`
has its own `mkdtemp` state dir and `playwright.log`; env is passed per fork
and never mutated; pids are per case; no module-level state is mutable.

### Success Criteria:

#### Automated Verification:

- [ ] The argv test now expects `--test-concurrency=19` and passes
- [ ] Each of the three files passes alone; `daemon-lifetime.test.js` runs
      alone in under 12 s
- [ ] The lane passes with 231 cases and 19 suites:
      `mise run test:unit:design-automation`
- [ ] 20 consecutive local lane runs pass; `mise run check` exits 0

#### Manual Verification:

- [ ] `jj diff` shows moves plus import and path rewrites only
- [ ] Contention evidence passes; measurement recorded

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

- [ ] The argv test expects `--test-concurrency=20` and passes
- [ ] Both files pass alone; `browser-warm-up-slow-first-launch.test.js` runs alone in
      about 15 s
- [ ] The lane passes with 231 cases and 20 suites
- [ ] 20 consecutive local lane runs pass; `mise run check` exits 0

#### Manual Verification:

- [ ] Moves plus import rewrites only; constants and bounds of `:76`,
      `:86`, `:156` untouched
- [ ] Contention evidence passes; measurement recorded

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

- [ ] The argv test expects `--test-concurrency=21` and passes
- [ ] Both files pass alone, each in under 13 s
- [ ] The lane passes with 231 cases and 21 suites
- [ ] 20 consecutive local lane runs pass; `mise run check` exits 0

#### Manual Verification:

- [ ] Moves plus import rewrites only
- [ ] Contention evidence passes; measurement and burst sizing recorded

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

- [ ] Each mutation fails its case before and after shortening, and the
      case passes once restored
- [ ] The lane passes with 231 cases and 21 suites
- [ ] 20 consecutive local lane runs pass
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] No converted case has fewer `assert` calls; any changed assertion is
      listed beside its replacement
- [ ] Contention evidence passes; final measurement recorded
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

- 20 local runs per phase; ≥2 CI `test-unit` jobs per OS per phase;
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

(Filled in during implementation: Baseline; Classification; Shared state;
Mutation runs; Concurrency runs; per-phase measurements; Final-code runs;
CI comparison.)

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
- **Pinned by**: none until the first split raises the floor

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
- **Pinned by**: none until Phase 2 adds the test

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
