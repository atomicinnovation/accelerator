---
type: "plan"
id: "2026-12-30-PP-1121-make-slow-chromium-cold-starts-visible"
title: "Make Slow Chromium Cold Starts Visible Implementation Plan"
date: "2026-12-30T07:08:14+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1121"
parent: "work-item:PP-1121"
blocked_by: ["plan:2026-12-29-PP-1114-stop-charging-the-cold-start-to-the-daemon-deadline"]
tags: ["design-automation", "playwright", "daemon", "ci", "flakes"]
revision: "a579a5588422484c17276c533ff3601db1ad7ced"
repository: "accelerator"
last_updated: "2026-12-30T07:08:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Make Slow Chromium Cold Starts Visible Implementation Plan

## Overview

Two small changes to the design-automation integration lane (PP-1121). The
daemon supervisor turns on Playwright's browser launch log, so a failed cold
start shows how far the launch got. The lane raises a CI warning, which fails
nothing, when the median cold start of a run is above 10 000 ms.

`PLAYWRIGHT` stands for `skills/design/inventory-design/scripts/playwright`.

## Current State Analysis

- `#startDaemon` builds each daemon's environment
  (`PLAYWRIGHT/supervised-daemon.js:410-417`). `ForkedDaemon` keeps the
  daemon's stderr, and `#diagnose` (`:386`) puts it in every failure of a
  wait: a passed deadline, an outlasted cold-start bound, a failed start-up
  and a lost connection. A passing test prints none of it.
- Playwright writes its launch log to stderr when `DEBUG` names `pw:browser`.
  Nothing sets `DEBUG` today.
- `browser-warm-up.js` uses the same supervisor, so it gets the log too.
- `describeColdStart` (`PLAYWRIGHT/request-phase-diagnosis.js:57`) renders
  `cold start <n>ms (…)`, and `daemonTest` prints it as the TAP line
  `# cold start <n>ms (…)`. Nothing reads those lines.
- `design_automation` (`tasks/test/integration.py:442`) holds the suites' TAP
  output in `result.stdout`. The warm-up is a separate `context.run`, so its
  cold start is not in it.
- `tasks/shared/workflow_annotations.py` writes annotations to a file that the
  `test-integration` job prints in its last step
  (`.github/workflows/main.yml:213-217`). A guard in
  `tests/unit/tasks/rust_cache_rules.py` already fails if a job runs a task
  that annotates without that step.

## Desired End State

- A failure during a cold start prints the `pw:browser` lines, with their
  times, under `daemon stderr:`.
- An unfiltered lane run whose median cold start is above 10 000 ms leaves one
  warning in the annotations file, and its result is unchanged.
- `tasks/README.md` says how to read both.

### Key Discoveries

Tried on 2026-12-30 with the pinned Playwright 1.64.1 and its Chromium, on
macOS:

- `DEBUG=pw:browser` alone is enough. No change to the shipped daemon is
  needed, and the `logger` launch option is deprecated.
- `pw:protocol` must stay off: it records the auth header.
  `daemon-runtime.test.js:513-515` checks that the header never reaches the
  daemon's stderr.
- With stderr on a pipe, each line starts with an ISO 8601 UTC time, whether
  or not `FORCE_COLOR` is set.
- A launch that never answers logs about 2.2 KB: `<launching> <command line>`
  and `<launched> pid=<n>`.
- Killing the daemon once `<launched>` is in its stderr fails the pending
  command with `DaemonConnectionLost`, phase `cold-start`, and the log in its
  message. So the runtime test needs no time bound of its own. The prototype
  took 1.6 s, 1 s of it a deliberate pause.
- A stand-in browser of `exec cat <&3 >/dev/null` never answers, and exits by
  itself when the daemon dies, because file descriptor 3 is Playwright's pipe
  to it.

## What We're NOT Doing

- Changing `run.js`, any non-test module in `lib/`, `PROTOCOL.md`, the
  launcher or a workflow.
- Changing the cold-start bound, a timeout or what fails the lane.
- Reporting the browser's CPU time. That question is with the user; a yes
  adds a phase after an amendment to the item.
- Filtering the log out of failures that come after the cold start.
- A changelog entry: nothing the plugin's users run changes.

## Implementation Approach

Two phases, each mergeable alone. Each starts from a failing test. No test
asserts how fast something happens; a wait ends on an event or on the test's
own timeout.

## Phase 1: Put the launch log in the failure evidence

### Changes Required

#### 1. The fake Playwright

**File**: `PLAYWRIGHT/lib/__fixtures__/playwright-that-evaluates-in-node/node_modules/playwright-core/index.mjs`
**Changes**: `launch` writes a launch line as its first act, as the real one
does. Comparing the whole of `DEBUG` also pins that no other namespace is on.

```js
function logLaunching() {
  if (process.env.DEBUG !== 'pw:browser') return;
  process.stderr.write(`${new Date().toISOString()} pw:browser <launching> /fake/chromium\n`);
}
```

#### 2. Unit tests (red)

**File**: `PLAYWRIGHT/lib/supervised-daemon-cold-start.test.js`
**Changes**: in "a cold start that never finishes fails at a bound longer than
the deadline, not at the deadline", also assert the evidence. That case's 12 s
bound leaves the daemon ample time to reach the launch under contention; the
3 s cases do not, so leave them alone.

```js
assert.match(failure.message, /daemon stderr:\n {2}\S+Z pw:browser <launching> /);
```

**File**: `PLAYWRIGHT/lib/browser-warm-up.test.js`
**Changes**: in "a warm-up whose launch never returns…", assert the same, and
raise its `deadlineMs` from 3000 to `CONTENTION_ALLOWANCE_MS + 1000`, so that
the launch has begun by then on a busy runner. The case's timeout already
allows for it.

#### 3. Runtime test (red)

**File**: `PLAYWRIGHT/daemon-runtime.test.js`
**Changes**: one test against the real playwright-core. It gives the daemon a
`TMPDIR` that the supervisor removes, because a killed daemon leaves
Playwright's profile directory behind.

```js
const BROWSER_THAT_NEVER_ANSWERS = '#!/bin/sh\nexec cat <&3 >/dev/null\n';

function failureOf(command) {
  return command.then(
    answer => assert.fail(`the daemon answered ${JSON.stringify(answer)}`),
    failure => failure
  );
}

daemonTest('a cold start that fails mid-launch carries the browser launch log', { timeout: 30000 }, async daemons => {
  const scratch = await daemons.tmpDir();
  const browser = resolve(scratch, 'browser');
  writeFileSync(browser, BROWSER_THAT_NEVER_ANSWERS, { mode: 0o755 });
  const daemon = await daemons.startDaemon({
    ACCELERATOR_DESIGN_BROWSER_EXECUTABLE: browser,
    TMPDIR: scratch,
  });

  const pending = failureOf(daemon.send({ protocol: 1, command: 'navigate', url: 'about:blank' }));
  const ended = pending.then(() => true, () => true);
  while (!daemon.stderr().includes('<launched>') && !(await Promise.race([ended, sleep(25, false)])));
  daemon.kill('SIGKILL');

  const { phase, message } = await pending;
  assert.equal(phase, 'cold-start', message);
  assert.match(message, /^ {2}\d{4}-\d\d-\d\dT[\d:.]+Z pw:browser <launching> /m);
  assert.match(message, /^ {2}\d{4}-\d\d-\d\dT[\d:.]+Z pw:browser <launched> pid=\d+$/m);
});
```

`sleep` is `setTimeout` from `node:timers/promises`. If the log never appears,
the supervisor's own limits end the wait and the assertions fail with its
message.

**File**: `tasks/test/integration.py`
**Changes**: raise `_EXPECTED_DESIGN_AUTOMATION_RUNTIME_CASES` from 38 to 40,
the new executed total (39 today plus this one). Update the TAP totals in
`tests/unit/tasks/test_design_automation_runtime_trees.py` to match.

#### 4. The supervisor (green)

**File**: `PLAYWRIGHT/supervised-daemon.js`
**Changes**: turn the log on for every daemon it starts.

```js
const BROWSER_LAUNCH_LOG = { DEBUG: 'pw:browser' };
```

```js
env: { ...process.env, ...BROWSER_LAUNCH_LOG, ...resolveRuntime(), ...baseEnv(stateDir), ...env },
```

It comes after `process.env`, so a `DEBUG` in the developer's shell cannot
bring in the protocol log. A test can still override it.

#### 5. Documentation

**File**: `tasks/README.md`, "The design-automation runtime lane"
**Changes**: after the paragraph on the evidence a failure carries, say that
the stderr includes Playwright's launch log, and how to read it:

- no `<launching>` line: Playwright had not got as far as starting Chromium;
- `<launching>` alone: the process was never created;
- `<launched>` followed by Chromium's messages or `<process did exit>`: the
  launch went wrong, and how;
- `<launched>` followed by silence: Chromium started and has not answered. A
  healthy Chromium is silent too, so this may be slow or stuck.

Say also that only the supervisor turns the log on, because it repeats what
pages print to their console.

### Success Criteria

#### Automated Verification

- [ ] Before step 4, the changed unit tests and the new runtime test fail for
      want of the log
- [ ] `mise run test:unit:design-automation` passes
- [ ] `mise run test:integration:design-automation` passes, and its output
      holds no `pw:browser` line
- [ ] `mise run test:unit:tasks --filter design_automation` passes
- [ ] `mise run check` exits 0
- [ ] `jj diff --stat` for the phase lists no `run.js` and no non-test module
      directly in `lib/`

---

## Phase 2: Warn when the median cold start is far above normal

### Changes Required

#### 1. Unit tests (red)

**File**: `tests/unit/tasks/test_design_automation_cold_starts.py` (new)
**Changes**: drive `integration.design_automation` with a mocked `Context`, as
`test_design_automation_runtime_trees.py` does, with `RUNNER_TEMP` set to
`tmp_path`, and read the annotations file:

- a median above 10 000 ms leaves exactly one `::warning` line holding the
  median, the count and the threshold, and the lane passes;
- the same with a failed test in the TAP: the warning is there, and the lane
  fails with its usual message;
- no annotations file after a median of exactly 10 000 ms, after a filtered
  run with a median above it, after a run with no cold start, or after a slow
  warm-up followed by cold starts of the usual length;
- one 30 000 ms cold start among many of 3000 ms raises nothing;
- the line `describeColdStart` renders is one the lane reads. Run `node
  --input-type=module` on a one-line import of
  `PLAYWRIGHT/request-phase-diagnosis.js`, prefix its output with `# `, and
  pass it to `finished_cold_starts_ms`;
- the threshold in `tasks/README.md` matches the constant, in the manner of
  `test_the_documented_cold_start_bound_is_the_one_daemon_tests_get`.

#### 2. The median and its annotation (green)

**File**: `tasks/test/cold_starts.py` (new)

```python
SLOW_MEDIAN_COLD_START_MS = 10_000

_FINISHED_COLD_START = re.compile(r"^# cold start (\d+)ms ", re.MULTILINE)


def finished_cold_starts_ms(tap: str) -> list[int]:
    return [int(ms) for ms in _FINISHED_COLD_START.findall(tap)]


def slow_cold_starts_warning(tap: str) -> Annotation | None:
    cold_starts = finished_cold_starts_ms(tap)
    if not cold_starts:
        return None
    median = statistics.median(cold_starts)
    if median <= SLOW_MEDIAN_COLD_START_MS:
        return None
    return Annotation(
        Severity.WARNING,
        "Chromium cold starts are slow in the design-automation lane",
        f"The median of {len(cold_starts)} cold starts was {median:.0f}ms, "
        f"above {SLOW_MEDIAN_COLD_START_MS}ms.",
    )
```

**File**: `tasks/test/integration.py`
**Changes**: in `design_automation`, straight after the suites' `context.run`
and before `tap_counts`, so that a failing lane still warns:

```python
if not selection.is_filtered:
    _warn_of_slow_cold_starts(result.stdout)
```

```python
def _warn_of_slow_cold_starts(tap: str) -> None:
    warning = slow_cold_starts_warning(tap)
    if warning is not None:
        annotate(warning, annotations_file(os.environ))
```

#### 3. Documentation

**File**: `tasks/README.md`, the same section
**Changes**: say that an unfiltered run whose median finished cold start is
above `SLOW_MEDIAN_COLD_START_MS` (10 s, in `tasks/test/cold_starts.py`)
raises a warning on the CI job and fails nothing; that the warm-up does not
count; and that job medians were 1.9 to 4.4 s over the 32 macOS jobs that set
the threshold.

### Success Criteria

#### Automated Verification

- [ ] The new tests fail before step 2 and pass after it:
      `mise run test:unit:tasks --filter cold_starts`
- [ ] `mise run test:unit:tasks` passes, including the guard that a job whose
      task annotates prints the annotations
- [ ] `mise run test:integration:design-automation` passes and raises no
      warning on an ordinary machine
- [ ] The bare `mise run` exits 0

#### Manual Verification

- [ ] The pull request's macOS and Ubuntu `Run integration tests` jobs pass,
      with no cold-start warning unless their logs show a median above 10 s

---

## Testing Strategy

The fake Playwright proves that every kind of supervised failure can carry the
log. The one test against the real playwright-core proves that `DEBUG` still
produces it, so a Playwright update that changes the log fails there. The
lane's Python tests feed it TAP text, and one test ties that text to what the
harness really prints.

No phase needs a slow runner to show the annotation. The unit tests cover the
file the job prints, and the job's last step already prints it.

## Performance Considerations

The runtime test adds one daemon and no real browser, about a second. The
warm-up unit case takes about 3 s longer, in a suite whose cases run side by
side. The log adds 2 to 3 KB of stderr per daemon, held in memory.

## Migration Notes

The branch is stacked on PR #379, itself stacked on PR #375. If either changes
in review, rebase and check the line references and the runtime case total.

## References

- Work item: `meta/work/PP-1121-show-why-a-chromium-cold-start-was-slow-in-the-design.md`
- The supervisor's deadline and bound:
  `meta/plans/2026-12-29-PP-1114-stop-charging-the-cold-start-to-the-daemon-deadline.md`
- Similar annotation: `tasks/shared/build_script_retry.py`
