---
type: "plan-review"
id: "2026-12-27-draft-gtwq46-stop-acquire-lock-misreading-a-released-lock-review-1"
title: "Plan Review: Stop acquire_lock Reading a Just-Released Lock as Unusable Implementation Plan"
date: "2026-12-27T19:46:01+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-27-draft-gtwq46-stop-acquire-lock-misreading-a-released-lock"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "security", "performance", "compatibility", "safety"]
review_number: 1
review_pass: 3
tags: ["build-system", "bootstrap", "bash-3.2", "macos"]
last_updated: "2026-12-27T19:57:54+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Stop acquire_lock Reading a Just-Released Lock as Unusable Implementation Plan

**Verdict:** REVISE

The fix itself is sound. Correctness traced every seam scenario hook by
hook against the pre-fix and fixed functions, and confirmed that a
positive observation can never misread a lock directory. Security,
architecture and performance agree that the `ACCELERATOR_LOCK_SEAM`
hook adds no capability beyond what `ACCELERATOR_BOOTSTRAP_DOWNLOADER`,
`BASH_ENV` and `PATH` already grant, and that it only runs on the
contended cold path. The weak spot is the test harness. Its seam
executable is an untyped rule interpreter whose failures are silent, so
scenario tests can pass without the scenario having happened. The
unset/empty-seam test depends on a sleep. The longest scenario's
runtime sits close to its timeout on macOS. Several tests that pass
from the start have no recorded mutation check. Three lenses also
question dropping device nodes from fail-fast when the research showed
`-b`/`-c` to be race-free.

### Cross-Cutting Themes

- **Device nodes lose fail-fast for no gain** (flagged by: safety,
  compatibility, correctness) — the research's zero-misread runs used
  `-L -f -p -S -b -c`. Dropping `-b`/`-c` turns an immediate "cannot
  create" into a 30 s stall followed by a misleading "timed out".
- **Seam-harness silence** (flagged by: test-coverage, code-quality,
  compatibility) — a crashing seam, or a rule that never fires, is
  ignored under the bootstrap's no-`-e` shell. A scenario then passes
  vacuously, or fails only through a 30 s timeout with no hint of why.
- **Live-owner scenario runtime vs timeout** (flagged by: performance,
  test-coverage, correctness) — about 29 polls of 4–5 Python starts
  each against `timeout=30` on shared macOS runners.
- **The seam's rationale and nature are unrecorded** (flagged by:
  architecture, security) — the seam injects a call at points inside
  the loop rather than replacing a step, and it runs inside the trust
  chain. The plan states neither, nor why it was chosen.
- **Static shape test coupling** (flagged by: code-quality,
  architecture, test-coverage) — regexes over the source text. Only
  `[[ ]]` is inspected, so other test forms bypass it.

### Tradeoff Analysis

- **Test fidelity vs shipped-code purity**: the seam puts a test hook
  in the launcher every user runs. A static test plus the stress
  harness alone would keep it out, but could not count polls for the
  live-owner reset or drive each interleaving deterministically. The
  work item requires the seam. Recommendation: keep it, wire it like
  the `fetch` seam, and record the rationale.
- **Static guard vs brittleness**: code quality would narrow the static
  test to the absence of `-e`/`-d`; test coverage wants it stricter (a
  whitelist). Recommendation: a line whitelist. shfmt makes the layout
  deterministic, and the test is the only guard against an unhooked
  observation.

### Findings

#### Major

- 🟡 **Test Coverage**: Seam actions that fail or never fire can let
  scenario tests pass vacuously
  **Location**: Phase 1, Sections 2–3
  The bootstrap ignores seam failures, and
  `_assert_bootstrap_waited_and_succeeded` only checks the outcome, so
  the creation test can pass without ever creating a directory
  mid-check.
- 🟡 **Code Quality**: Seam executable is a stringly-typed rule
  interpreter out of proportion to the scenarios it serves
  **Location**: Phase 1, Section 2
  The engine lives in an unlinted source string, and rules refer to
  each other by name strings: a typo means a silent non-firing and a
  30 s timeout.
- 🟡 **Test Coverage**: Unset/empty-seam test relies on a 0.5 s sleep
  and never proves the bootstrap polled
  **Location**: Phase 1, Section 3
  On a slow runner the release can come before the first `mkdir`, so
  the empty-string guard is never exercised.
- 🟡 **Test Coverage** (with performance, correctness): Live-owner
  reset test may come close to its 30 s timeout on macOS CI
  **Location**: Phase 1, Section 3; Performance Considerations
  About 29 polls at 4–5 interpreter starts each could take 15–25 s on a
  loaded `macos-latest` runner.
- 🟡 **Test Coverage**: Tests that pass on day one have no documented
  mutation check
  **Location**: Phase 1, Section 3; Success Criteria
  Neither the live-owner reset nor the empty-seam guard is shown to
  fail when the behaviour it pins is removed.

#### Minor

- 🔵 **Safety / Compatibility**: Device nodes switch from fail-fast to
  a 30 s+ timeout, though the research validated `-b`/`-c`
  **Location**: What We're NOT Doing; Phase 2, Section 2
- 🔵 **Correctness**: An unreached removal gap hangs until timeout
  instead of being skipped
  **Location**: Phase 1, Section 3; Phase 2, Section 1
  Nothing releases the live-owned lock if the gap's hook never runs.
- 🔵 **Security**: Seam runs inside the trust chain; the plan should
  record why that is acceptable
  **Location**: Phase 1, Section 4
- 🔵 **Architecture**: Permanent test-only hook adopted without
  recording why
  **Location**: Implementation Approach / Phase 1, Section 4
- 🔵 **Architecture**: The lock seam injects a call where existing
  seams replace a step, and the header comment does not say so
  **Location**: Phase 1, Section 4
- 🔵 **Architecture**: The seam is wired differently from the existing
  `fetch` seam
  **Location**: Phase 1, Section 4
- 🔵 **Architecture / Code Quality**: The static shape test ties the
  suite to the function's exact text
  **Location**: Phase 2, Section 1
- 🔵 **Test Coverage**: Static shape test only inspects `[[ ]]`, so
  other test forms bypass it
  **Location**: Phase 2, Section 1
- 🔵 **Safety**: Seam executable inherits the bootstrap's stdout and
  has no time bound
  **Location**: Phase 1, Section 4
- 🔵 **Safety**: Stress harness should pin a scratch lock path, clean
  up its flipper, and refuse a missing function
  **Location**: Phase 3, Step 1
- 🔵 **Code Quality**: Four overlapping terms with an off-by-one
  gap/hook-index mapping
  **Location**: Phase 1, Sections 2–3
- 🔵 **Code Quality**: Rule action names don't match the lock's domain
  vocabulary (`disown` also collides with a bash builtin)
  **Location**: Phase 1, Section 2
- 🔵 **Code Quality**: `lock_seam` and its header comment name the
  mechanism, not when it runs
  **Location**: Phase 1, Section 4
- 🔵 **Test Coverage**: No check that each positive observation is
  necessary for its fail-fast case
  **Location**: Phase 2, Success Criteria
- 🔵 **Test Coverage / Code Quality**: Per-gap structure (loop vs
  parametrisation) is unspecified
  **Location**: Phase 1, Section 3
- 🔵 **Compatibility**: An empty symlinked target directory may let
  uutils `mkdir` + `claim_lock` succeed on Ubuntu 26.04
  **Location**: Phase 1, Section 1
- 🔵 **Performance**: Per-poll cost estimate may be optimistic on macOS
  CI
  **Location**: Performance Considerations

#### Suggestions

- 🔵 **Performance**: Cut seam interpreter start-up by skipping site
  import
- 🔵 **Performance**: State that the seam and the extra stat never
  reach the warm path
- 🔵 **Security**: Consider gating code-executing seams behind the dev
  marker for defence in depth
- 🔵 **Safety**: Make explicit that unclassified kinds never reach the
  reclaim arm
- 🔵 **Architecture**: Phase 1 alone puts a test asserting the bug on
  main
- 🔵 **Compatibility**: Seam failures surface only as 30 s timeouts
- 🔵 **Correctness**: The `lock or concurrent` filter does not select
  the decimal-ceiling test
- 🔵 **Test Coverage**: The `lock_seam` filter used for red
  confirmation also selects a passing test

### Strengths

- ✅ Extracting `lock_path_is_unusable` names the decision. The final
  body of independent positive observations is simpler to reason about
  than the interdependent `-e`/`-d` pair.
- ✅ Phase 1 is truth-table equivalent to the inline compound. Removal,
  creation, plain-run and live-owner scenarios produce the claimed
  outcomes (traced hook by hook).
- ✅ Pinning the misread and then flipping it gives a deterministic
  regression test for a rare race. The creation scenario also guards
  the swapped-order regression.
- ✅ The seam adds no capability beyond the downloader seam, `BASH_ENV`
  and `PATH`. It passes only a literal integer, and its exit status is
  ignored, so it cannot change the lock decision.
- ✅ `acquire_lock` only runs on the contended cold path, so warm
  invocations pay nothing.
- ✅ The bash stays within the 3.2 floor and is safe under
  `set -uo pipefail`. The file tests are bash builtins, so uutils on
  Ubuntu 26.04 does not affect them.
- ✅ A missed non-directory can never be reclaimed, because
  `cat "${lock_dir}/pid"` fails on it.
- ✅ The phases are ordered for rollback: a behaviour-preserving
  refactor, then a one-function fix.

### Recommended Changes

1. **Restore device-node fail-fast with `-b` and `-c`** (addresses:
   device nodes) — six observations. The research's race-free runs
   already included them.
2. **Move the seam into a linted module with typed scenarios, and make
   its silence loud** (addresses: rule interpreter, vacuous passes,
   seam failures surface as timeouts, vocabulary, action names) —
   `tests/integration/support/lock_seam.py`, typed triggers and
   actions, rule-name validation, an error file, and every required
   rule asserted to have fired.
3. **Gate the unset/empty-seam test's release on an observed poll**
   (addresses: sleep-based test) — use a `sleep` PATH shim in the
   style of `racing_mkdir_path`.
4. **Shorten the live-owner scenario, cut the per-hook cost, and size
   the timeouts** (addresses: runtime vs timeout, cost estimate, site
   import).
5. **Add mutation checks** (addresses: day-one passes, per-observation
   necessity).
6. **Wire the seam like `fetch`, send its stdout to stderr, and record
   its rationale and nature** (addresses: wiring, trust chain,
   unrecorded rationale, injection vs replacement, stdout).
7. **Whitelist the static test by line** (addresses: `[[ ]]`-only,
   coupling).
8. **Fix unreached removal gaps, parametrise gaps, rename
   `_KNOWN_REMOVAL_MISREADS`, seed the symlinked directory, harden the
   stress harness, and correct the filters** (addresses: the remaining
   minors and suggestions).

## Per-Lens Results

### Architecture

**Summary**: Sound. A named, cohesive check, a local fix and a narrow
seam interface. The permanent test hook in the root-of-trust launcher
has precedent and the work item requires it, but the plan does not
record why it was chosen. It is a new kind of seam: it injects a call
rather than replacing a step.

**Findings**:
- minor/high — Phase 1 §4 — Permanent test-only hook adopted without
  recording why.
- minor/high — Phase 1 §4 — The seam injects a call where existing
  seams replace a step; the header comment should say so.
- minor/medium — Phase 1 §4 — Wired differently from the `fetch` seam;
  decide once at startup.
- minor/medium — Phase 2 §1 — The static test ties the suite to the
  function's exact text.
- suggestion/medium — Phase 1 §3 — Phase 1 alone puts a test asserting
  the bug on main; name it as a known defect or land both phases in one
  PR.

### Code Quality

**Summary**: The production change is small and clean. The seam is a
JSON-driven mini rule engine in an unlinted source string, with
overlapping vocabulary and off-domain names.

**Findings**:
- major/medium — Phase 1 §2 — Seam executable is a stringly-typed rule
  interpreter. Put it in a module and use typed scenario values.
- minor/high — Phase 1 §2–3 — Four overlapping terms with an
  off-by-one gap/hook mapping.
- minor/medium — Phase 1 §2 — `create_unowned`/`own`/`disown` don't
  match make/claim/release; `disown` is a bash builtin.
- minor/medium — Phase 1 §4 — `lock_seam` names the mechanism. The
  header comment defines the hook in terms of itself.
- minor/medium — Phase 2 §1 — The regex shape test is brittle.
- suggestion/medium — Phase 1 §3 — The removal test has branching
  assertions and an ambiguous loop/skip structure.

### Test Coverage

**Summary**: Proportionate, and the misread is pinned before it is
fixed. Seam silence can produce vacuous passes, the empty-seam test
depends on a sleep, day-one passes are not mutation-checked, and the
live-owner runtime is close to its timeout.

**Findings**:
- major/high — Phase 1 §2–3 — Seam actions that fail or never fire can
  let tests pass vacuously.
- major/medium — Phase 1 §3 — The empty-seam test relies on a 0.5 s
  sleep.
- major/medium — Phase 1 §3 — The live-owner reset may come close to
  its 30 s timeout.
- major/high — Phase 1 §3 — Day-one passes have no mutation check.
- minor/medium — Phase 2 — No check that each observation is necessary
  for its fail-fast case.
- minor/medium — Phase 2 §1 — The static test only inspects `[[ ]]`.
- minor/low — Phase 1 §3 — Loop vs parametrisation is unspecified.
- suggestion/high — Success Criteria — The `lock_seam` filter also
  selects a passing test.

### Correctness

**Summary**: The core fix holds up, and the scenarios produce the
claimed outcomes, except that an unreached removal gap hangs rather
than skips. The static regex matches the proposed text. The
device-node timeout is correctly reasoned.

**Findings**:
- minor/high — Phase 1 §3 / Phase 2 §1 — An unreached removal gap
  hangs until timeout.
- minor/medium — Phase 1 §3 — The live-owner scenario's duration may
  approach the 30 s timeout.
- suggestion/medium — Phase 2 Success Criteria — The `lock or
  concurrent` filter misses the decimal-ceiling test.

### Security

**Summary**: The seam does not widen the trust boundary. Env control
already implies code execution, and the downloader seam has the same
power at the same stage. It is safe when unset or empty, and it has no
injection path. It runs inside the trust chain, and the plan should say
why that is acceptable.

**Findings**:
- minor/high — Phase 1 §4 — Seam runs inside the trust chain; record
  the rationale.
- suggestion/medium — Phase 1 §4 — Consider gating code-executing seams
  behind the dev marker.

### Performance

**Summary**: The production cost is negligible: cold path only. The
cost that matters is test runtime from per-hook Python starts in a
serial lane.

**Findings**:
- minor/high — Phase 1 §3 — The live-owner scenario uses far more polls
  than it needs.
- minor/medium — Performance Considerations — The per-poll estimate may
  be optimistic on macOS.
- suggestion/medium — Phase 1 §2 — Skip `site` import in the seam.
- suggestion/high — Performance Considerations — State that warm paths
  never reach the seam.

### Compatibility

**Summary**: Within the bash 3.2 floor and safe under `set -uo
pipefail`. The file tests are builtins. The Python features suit 3.14.
The one behaviour change is device nodes timing out.

**Findings**:
- minor/high — What We're NOT Doing / Phase 2 §2 — Device nodes switch
  from fail-fast to a timeout. Add `-b`/`-c`.
- minor/low — Phase 1 §1 — An empty symlinked target directory may let
  uutils `mkdir` + `claim_lock` succeed. Seed a `pid`.
- suggestion/medium — Phase 1 §4 — Seam failures surface only as
  timeouts.

### Safety

**Summary**: Low operational risk, and no new destructive path. A
missed kind is never reclaimed. Residual items: the seam's stdout and
lack of a time bound, stress-harness hygiene, and the device-node
stall.

**Findings**:
- minor/medium — Phase 1 §4 — The seam inherits stdout and has no time
  bound.
- minor/medium — Phase 3 §1 — The stress harness should pin a scratch
  path, kill its flipper, and check the function exists.
- minor/high — What We're NOT Doing — The device-node stall, though
  `-b`/`-c` are race-free.
- suggestion/medium — Phase 2 §2 — Make explicit that unclassified
  kinds never reach reclaim.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-27

**Verdict:** COMMENT

Not applied, because they contradict the work item's acceptance
criteria (raised with the user instead): adding `-b`/`-c` observations,
shortening the live-owner scenario below 20 live-owner polls, and gating
the seam behind the dev marker. The plan now records what a device node
at the lock path does instead: it stalls without being reclaimed.

### Previously Identified Issues

- 🟡 **Test Coverage**: Seam actions that fail or never fire can let
  scenario tests pass vacuously — Resolved (`assert_played`, an
  `errors` file, `must_fire` rules)
- 🟡 **Code Quality**: Seam executable is a stringly-typed rule
  interpreter — Resolved (a linted stdlib module, typed triggers and
  actions, rules referenced by object)
- 🟡 **Test Coverage**: Unset/empty-seam test relies on a sleep —
  Resolved (a `sleep` PATH shim gates the release)
- 🟡 **Test Coverage**: Live-owner reset near its timeout — Partially
  resolved (`timeout=60`, `python -S`, macOS timings recorded;
  shortening not applied, per the work item)
- 🟡 **Test Coverage**: Day-one passes have no mutation check —
  Resolved (`waited=0`, `${VAR+set}` and per-observation mutations)
- 🔵 **Safety / Compatibility**: Device nodes lose fail-fast — Not
  applied (work item scope); the consequence is documented
- 🔵 **Correctness**: Unreached removal gap hangs — Resolved (fallback
  release)
- 🔵 **Security**: Seam inside the trust chain unrecorded — Resolved
- 🔵 **Architecture**: Rationale unrecorded; injection vs replacement;
  `fetch`-style wiring; Phase 1 asserting the bug on main — Resolved
- 🔵 **Architecture / Code Quality / Test Coverage**: Static test
  coupling and `[[ ]]`-only inspection — Resolved (line whitelist)
- 🔵 **Safety**: Seam stdout and time bound; stress-harness hygiene —
  Resolved
- 🔵 **Code Quality**: Vocabulary, action names, header wording —
  Resolved
- 🔵 **Test Coverage**: Per-observation necessity; loop vs
  parametrisation; filters — Resolved
- 🔵 **Compatibility**: Empty symlinked target directory — Resolved
- 🔵 **Performance**: Warm path, `site` import, per-poll estimate —
  Resolved

### New Issues Introduced

- 🟡 **Correctness / Test Coverage / Code Quality / Architecture /
  Performance**: The live-owner test asserted `polls() == 29`, but the
  scenario records 28 poll starts — fixed in the plan (28, about 140
  hook runs)
- 🔵 **Correctness / Test Coverage**: Order of the skip and
  `assert_played` unspecified — fixed (skip, then `assert_played`, then
  the outcome)
- 🔵 **Test Coverage**: Dropping `-L` does not fail symlink-to-file
  (`-f` catches it) — fixed
- 🔵 **Test Coverage**: Creation scenario lacked a swapped-order
  mutation check — added
- 🔵 **Test Coverage**: Post-fix skips could hide a regression — fixed
  (Phase 2 replaces the skip with a reached assertion)
- 🔵 **Correctness**: The background-thread release could hit the
  misread in Phase 1 — fixed (the `sleep` shim releases inside the
  poll's sleep)
- 🔵 **Compatibility**: Stub invocation unspecified; a seam that cannot
  start shows only as a timeout — fixed (absolute path with
  `shlex.quote`, a `--self-check` at setup, `describe()` in assertion
  messages)
- 🔵 **Code Quality**: Scenario format split across two modules —
  fixed (`LockSeam` moved into the support module); header sentence
  reworded; plain-run test renamed
- 🔵 **Architecture**: `lock_seam` placed in the transport section;
  "either commit set could merge" wording — fixed
- 🔵 **Safety**: Seam inherits stdin; harness leaves its scratch
  directory — fixed (`</dev/null`; the trap removes the directory)

### Assessment

One major issue (the poll count) and no criticals, which is below the
REVISE threshold. Every pass-2 finding has been applied to the plan. A
focused pass 3 checks the edits.

## Re-Review (Pass 3) — 2026-12-27

**Verdict:** COMMENT

Focused pass over the pass-2 edits (correctness, test coverage, code
quality).

### Previously Identified Issues

- 🟡 **Correctness et al.**: Live-owner poll count — Resolved (28,
  traced: claim at poll 5, emptied at 25, release at 28; without the
  reset the run times out at poll 26)
- 🔵 **Correctness / Test Coverage**: Order of the skip and
  `assert_played` — Resolved
- 🔵 **Correctness**: Background-thread release racing the misread —
  Resolved (the shim releases inside the sleep)
- 🔵 **Test Coverage**: `-L` mutation outcomes; swapped-order mutation;
  post-fix skips — Resolved. The Phase 2 red-step list traces exactly
  against the pre-fix code.
- 🔵 **Code Quality**: Scenario format ownership, header wording,
  plain-run name — Resolved

### New Issues Introduced

- 🔵 **Test Coverage / Code Quality**: With `assert_played` before the
  outcome check, run-truncating mutations would fail on an unfired rule
  rather than on the bootstrap's message — fixed (outcome first, then
  `assert_played`)

### Assessment

The plan is ready for implementation. Every finding has been applied,
apart from three that conflict with the work item's acceptance criteria
and are left to the user: device-node observations, a shorter
live-owner scenario, and dev-marker gating of the seam.
