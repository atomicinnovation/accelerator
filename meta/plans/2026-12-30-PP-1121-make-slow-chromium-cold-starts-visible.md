---
type: "plan"
id: "2026-12-30-PP-1121-make-slow-chromium-cold-starts-visible"
title: "Make Slow Chromium Cold Starts Visible Implementation Plan"
date: "2026-12-30T07:08:14+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1121"
parent: "work-item:PP-1121"
blocked_by: ["plan:2026-12-29-PP-1114-stop-charging-the-cold-start-to-the-daemon-deadline"]
tags: ["design-automation", "playwright", "daemon", "ci", "flakes"]
revision: "a579a5588422484c17276c533ff3601db1ad7ced"
repository: "accelerator"
last_updated: "2026-12-31T20:37:08+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Make Slow Chromium Cold Starts Visible Implementation Plan

## Overview

Three small changes to the design-automation integration lane (PP-1121). The
daemon supervisor turns on Playwright's browser launch log, so a failed cold
start shows how far the launch got. It also lists the browser's processes with
their state and CPU time, so that a slow launch can be told from a stuck one.
The lane raises a CI warning, which fails
nothing, when the median cold start of a run is above 10 000 ms.

**Decision, 2026-12-30 (coordinator).** A failed cold start also shows the
browser's CPU time: the user wanted a slow launch told from a stuck one, and
the launch log alone cannot do it. A probe on the same day found that CPU time
cannot either, unless the process state stands beside it, so Phase 2 shows
both.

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
- `processTable` (`:89`) already runs `ps`, and `descendantsOf` (`:103`) finds
  a daemon's descendants in it, so that a wedged daemon is killed with its
  browser. The daemon starts no process but its browser.
- `#diagnose` also runs when nobody will read it. Once a supervision settles,
  it destroys the open requests, and each comes back through `#send`'s
  `catch` to be diagnosed. That happens after a passed deadline, and in a
  passing test whose body leaves a command pending.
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
  times, under `daemon stderr:`, and above it the browser's processes.
- An unfiltered lane run whose median cold start is above 10 000 ms leaves one
  warning in the annotations file, and its result is unchanged.
- `tasks/README.md` says how to read all three.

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

The browser's processes, probed the same day with Playwright 1.59.1 on macOS and
in an x86-64 Linux container (the work item has the figures):

- CPU time alone cannot tell slow from stuck. A real Chromium that could not
  hear Playwright showed as much CPU time as a healthy start, and one starved
  of CPU showed no more. The state can: the starved one had a process ready to
  run in every reading, and the stuck one slept once it had settled.
- One reading is enough. The slowest starved launch gained 0.06 s of CPU time
  in 19 s, so a second reading a moment later might show no growth either, and
  waiting for it would delay the failure.
- `ps -A -o pid=,ppid=,pgid=,state=,time=,ucomm=` works on both systems. Linux
  rounds `time` down to whole seconds, so the evidence prints it as `ps` gives
  it, not a sum that would look exact.
- One `ps` took 20 to 260 ms on a machine under heavy load.
- macOS showed `S` for a process that had slept for 24 s, not the `I` its
  manual describes, and printed `time` with a full stop under a German locale.
- A prototype of Phases 1 and 2's supervisor changes passed its new tests and
  the existing supervisor and warm-up suites on macOS, and its new tests on
  Linux. With the real playwright-core on macOS, the browser it
  launched was the daemon's child.

## What We're NOT Doing

- Changing `run.js`, any non-test module in `lib/`, `PROTOCOL.md`, the
  launcher or a workflow.
- Changing the cold-start bound, a timeout or what fails the lane.
- Taking two readings of the CPU time, reading `/proc` for finer figures on
  Linux, or judging "slow" or "stuck" in code. The evidence shows what was
  read, and the README says how to read it.
- Reading the processes for a failure outside the cold start.
- Filtering the log out of failures that come after the cold start.
- A changelog entry: nothing the plugin's users run changes.

## Implementation Approach

Three phases, each mergeable alone. Phase 2 follows Phase 1 because it changes
the same file, test and README paragraph, and its reading matters most when
the log ends in silence. Phase 3 touches neither. Each starts from a failing
test. No test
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

**File**: `PLAYWRIGHT/lib/supervised-daemon.test.js`
**Changes**: one new case, in the manner of "a daemon starts in its own state
directory whatever the environment names": with `pw:protocol` as the test
process's own `DEBUG`, send `WARM_UP`, then wait with `eventually` for the
launch line in the daemon's stderr. The answer can arrive before the line does,
because they travel by different routes.

**File**: `PLAYWRIGHT/lib/daemon-test-declaration.test.js`
**Changes**: assert that the report of the passing "a cold command" holds no
`pw:browser`.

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

async function launchedOrEnded(daemon, command) {
  let ended = false;
  command.catch(() => {}).then(() => {
    ended = true;
  });
  while (!ended && !daemon.stderr().includes('<launched>')) {
    await sleep(25);
  }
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
  await launchedOrEnded(daemon, pending);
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

**File**: `tasks/test/unit.py`
**Changes**: raise `_EXPECTED_DESIGN_AUTOMATION_CASES` to the `# pass` count of
an unfiltered `mise run test:unit:design-automation`: at least 262, 261 today
plus one.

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

- [x] Before step 4, the changed unit tests and the new runtime test fail for
      want of the log. Seen: four unit cases, and the runtime case with
      `ColdStartOutlastedItsBound`, "began launching Chromium 31453ms ago" and
      no stderr, as on `main` on 2026-12-31. The assertion that a passing test
      stays silent is a guard, so it passed before and after.
- [x] `mise run test:unit:design-automation` passes: 269 cases
- [x] `mise run test:integration:design-automation` passes, and its output
      holds no `pw:browser` line: 40 cases, no such line
- [x] `mise run test:unit:tasks --filter design_automation` passes
- [x] `mise run check` exits 0
- [x] `jj diff --stat` for the phase lists no `run.js` and no non-test module
      directly in `lib/`

---

## Phase 2: Show the browser's processes in the failure evidence

A failure in a cold start gains these lines, above `daemon stderr:`. They come
from the prototype on Linux:

```
browser processes (pid, state, CPU time, name):
  59 S 00:00:00 MainThread
  66 S 00:00:01 MainThread
```

### Changes Required

#### 1. The process table (red, then green)

**File**: `PLAYWRIGHT/lib/process-table.test.js` (new)
**Changes**: three cases:

- this test's own process is in the table, with its parent, a state, a CPU
  time of the form `ps` uses on either system, and a name;
- a reading that outlasts its limit is given up: with a `ps` of
  `exec sleep 600` and a limit of 200 ms, it throws `ETIMEDOUT`;
- descendants include children of children, and nothing else.

**File**: `PLAYWRIGHT/process-table.js` (new)
**Changes**: `processTable` and `descendantsOf` move here from
`supervised-daemon.js`. The reading gains three columns and a limit, and it
throws when it fails.

```js
const COLUMNS = ['pid=', 'ppid=', 'pgid=', 'state=', 'time=', 'ucomm='].join(',');

function processOn(line) {
  const [pid, ppid, pgid, state, cpuTime, ...name] = line.trim().split(/\s+/);
  return { pid: Number(pid), ppid: Number(ppid), pgid: Number(pgid), state, cpuTime, name: name.join(' ') };
}

export function isRunning(pid, table) {
  return table.some(entry => entry.pid === pid && !entry.state.startsWith('Z'));
}

export function readProcessTable({ ps = 'ps', timeoutMs } = {}) {
  return execFileSync(ps, ['-A', '-o', COLUMNS], {
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'ignore'],
    timeout: timeoutMs,
    killSignal: 'SIGKILL',
  })
    .trim()
    .split('\n')
    .map(processOn);
}
```

#### 2. The fake Playwright

**File**: `PLAYWRIGHT/lib/__fixtures__/playwright-that-evaluates-in-node/node_modules/playwright-core/index.mjs`
**Changes**: the fake browser's helper uses `FAKE_PLAYWRIGHT_HELPER_CPU_MS` of
CPU time by its own `process.cpuUsage()`, then idles. The default is 0, so
today's tests are unaffected.

#### 3. Supervisor tests (red)

**File**: `PLAYWRIGHT/lib/supervised-daemon-browser-processes.test.js` (new)
**Changes**: nine cases against the fake Playwright. Those that count
readings pass a `readProcesses` option that records its argument and returns
an empty table. The first two pass one that runs the real `ps` with a limit of
`CONTENTION_ALLOWANCE_MS`, so that a busy runner cannot fail them.

| Case | Asserts |
|---|---|
| The browser waits, its helper used 1500 ms of CPU time, and page setup never finishes; the bound is 12 s | both are listed by pid, each with a state; the helper shows at least 1 s, the browser less |
| A launch that never returns and starts no process | `browser processes: none` |
| The same launch, with the default `readProcesses` | `none`, or `could not be read` with `ETIMEDOUT` |
| The daemon is killed during its launch, and the table lacks it or shows it as a zombie | `browser processes: could not be read (the daemon has gone)` |
| `readProcesses` throws | `browser processes: could not be read (<why>)`; the class, the phase and the time of the failure are those it has today |
| A cold start that finishes | no reading |
| A command that fails after its cold start | no reading, and no such line |
| A body that ends with a cold start still running; it waits for `browser_launch_began_at_ms` first | the abandoned command is rejected in `cold-start`, and there was no reading |
| A cold start that fails | after its daemon has exited, exactly one reading, with a limit of 500 ms |

The first case is safe on a busy runner: the helper has about 11 s in which to
get 1 s of CPU time.

**File**: `PLAYWRIGHT/daemon-runtime.test.js`
**Changes**: in Phase 1's test, read the process table before killing the
daemon. After the two assertions on the log, take the pid from the message's
`<launched>` line and assert that it is among the daemon's descendants in that
table. This holds the real Playwright to starting its browser as the daemon's
child, and a missing log still fails with the supervisor's message.

**File**: `PLAYWRIGHT/lib/daemon-test-declaration.test.js`
**Changes**: the passing "a cold command" report holds no `browser processes`
either.

#### 4. The supervisor (green)

**File**: `PLAYWRIGHT/supervised-daemon.js`
**Changes**: `#diagnose` reads the processes of a daemon that is failing in
its cold start, unless the supervision has already ended.

```js
browserProcesses: phase === PHASES.COLD_START && !this.#closure ? this.#browserProcessesOf(daemon) : null,
```

```js
#browserProcessesOf(daemon) {
  try {
    const table = this.#options.readProcesses({ timeoutMs: BROWSER_PROCESSES_READING_MS });
    if (!isRunning(daemon.pid, table)) return { unreadable: 'the daemon has gone' };
    return { processes: descendantsOf(daemon.pid, table) };
  } catch (error) {
    return { unreadable: error.message };
  }
}
```

`readProcesses` is a new option that defaults to `readProcessTable`, and
`BROWSER_PROCESSES_READING_MS` is 500. `renderFailure` prints the result:

```js
function describeBrowserProcesses({ unreadable, processes }) {
  if (unreadable) return [`browser processes: could not be read (${unreadable})`];
  if (processes.length === 0) return ['browser processes: none'];
  return [
    'browser processes (pid, state, CPU time, name):',
    ...processes.map(({ pid, state, cpuTime, name }) => `  ${pid} ${state} ${cpuTime} ${name}`),
  ];
}
```

A browser whose daemon has gone belongs to another parent, so an empty list
would wrongly say that there was none.

The failure is decided before the reading, so the reading cannot change its
kind. The limit keeps the report inside the 1 s between a test's daemon
deadline and its `node --test` timeout. `#killWithItsBrowser` keeps its own
reading, with no limit, and treats one that fails as an empty table, as today.

#### 5. The lane's floors

**File**: `tasks/test/unit.py`
**Changes**: raise `_EXPECTED_DESIGN_AUTOMATION_SUITES` from 23 to 25 and
`_EXPECTED_DESIGN_AUTOMATION_CASES` to the `# pass` count of an unfiltered run:
at least 274, Phase 1's 262 plus twelve.

#### 6. Documentation

**File**: `tasks/README.md`, "The design-automation runtime lane"
**Changes**: after Phase 1's reading of the launch log, replace "this may be
slow or stuck" with how the browser's processes settle it:

- a process that is running or ready to run (`R`), or waiting for a disk (`D`
  on Linux, `U` on macOS): slow; the browser would go on if it could;
- all asleep (`S`): most likely stuck;
- CPU time far above that of a healthy start on the same system: the browser is
  working or spinning. A healthy start took about 0.2 s on macOS, and 2 s in an
  emulated Linux container, so expect less on a native runner. Little CPU time
  says nothing by itself;
- `none`: the daemon had no browser process.

Say also that only the state's first letter matters, that it is one instant, that Linux shows the state of a process's
main thread and whole seconds only, and that a reading is given up after
500 ms.

### Success Criteria

#### Automated Verification

- [x] Before steps 1 and 4 turn green, the new tests fail for want of the
      module and of the evidence. The three cases without a reading are guards,
      so they passed before and after, and so did the runtime case's new check.
- [x] `mise run test:unit:design-automation` passes, on macOS here and on
      Linux in the pull request's CI: 287 cases on each, on Linux in job
      164149550543 of #409. The review's fixes then add four cases.
- [x] `mise run test:integration:design-automation` passes, and its output
      holds no `browser processes` line: 40 cases, no such line
- [x] `mise run check` exits 0
- [x] `jj diff --stat` for the phase lists no `run.js` and no non-test module
      directly in `lib/`

---

## Phase 3: Warn when the median cold start is far above normal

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
- an even count whose middle two are 9000 and 12 000 ms warns of a median of
  10500ms;
- an annotations file that cannot be written leaves the lane's result as it
  was, and says so on stderr;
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
        f"The median of {len(cold_starts)} cold starts was {median:g}ms, "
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
        annotate_or_report(warning, annotations_file(os.environ))
```

**File**: `tasks/shared/workflow_annotations.py`
**Changes**: `annotate_or_report` calls `annotate` and prints an `OSError` to
stderr. It is the `try` block of `_annotate` in
`tasks/shared/build_script_retry.py`, which then calls it too, and it keeps the
message `could not write the annotation "<title>": <error>`.

**File**: `tests/unit/tasks/shared/test_build_script_retry.py`
**Changes**: "an annotation that cannot be written still gives exactly one
retry" patches `annotate` on `workflow_annotations`, where it is now called.

#### 3. Documentation

**File**: `tasks/README.md`, the same section
**Changes**: say that an unfiltered run whose median finished cold start is
above `SLOW_MEDIAN_COLD_START_MS` (10 s, in `tasks/test/cold_starts.py`)
raises a warning on the CI job and fails nothing; that the warm-up does not
count; and that job medians were 1.9 to 4.4 s over the 32 macOS jobs that set
the threshold.

### Success Criteria

#### Automated Verification

- [x] The new tests fail before step 2 and pass after it:
      `mise run test:unit:tasks --filter cold_starts`. Seen: seven of the 13
      fail before the lane calls the new code; the other six are guards
- [x] `mise run test:unit:tasks` passes, including the guard that a job whose
      task annotates prints the annotations: 15518 cases
- [x] `mise run test:integration:design-automation` passes and raises no
      warning on an ordinary machine: 40 cases, a median of 176 ms
- [x] The bare `mise run` exits 0

#### Manual Verification

- [ ] The pull request's macOS and Ubuntu `Run integration tests` jobs pass,
      with no cold-start warning unless their logs show a median above 10 s.
      A pull request has no macOS job, so that one runs after the merge

---

## Testing Strategy

The new supervisor tests run a real `ps` over real processes on both systems,
in the macOS and Linux unit jobs. They fix what is printed, when it is read
and how often. What a reading means rests on the probe, not on a test: no test
can make a runner slow on demand.

The fake Playwright proves that every kind of supervised failure can carry the
log. The one test against the real playwright-core proves that `DEBUG` still
produces it, so a Playwright update that changes the log fails there. The
lane's Python tests feed it TAP text, and one test ties that text to what the
harness really prints.

No phase needs a slow runner to show the annotation. The unit tests cover the
file the job prints, and the job's last step already prints it.

## Performance Considerations

A passing test runs no `ps`. A failed cold start runs one, for at most 500 ms.
The new supervisor suite takes about 13 s, beside suites as long.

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

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Turn the launch log on through the daemon's environment

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - the `logger` launch option, which Playwright marks as deprecated
  - Chromium's own verbose log, a launch argument in the shipped daemon
- **Why**: the supervisor already keeps the daemon's stderr, so a failure
  carries the log and the shipped daemon does not change. The log comes after
  the inherited environment, so a developer's `DEBUG` cannot bring in
  `pw:protocol`, which records the auth header.
- **Cost**: a failure after the cold start carries the log too.
- **Enforced at**:
  `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` —
  `const BROWSER_LAUNCH_LOG_TO_STDERR = {`
- **Pinned by**:
  - `lib/supervised-daemon.test.js::whatever the environment asks Playwright to log`
  - `daemon-runtime.test.js::a cold start that fails mid-launch carries the browser launch log and no secret`

### D2: Drop an inherited `DEBUG_FILE`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: leave it, as the plan did, since CI does not set it
- **Why**: with `DEBUG_FILE` set, Playwright 1.64.1 writes its log to that file
  and nothing to stderr, so the evidence would say that Chromium was never
  launched.
- **Cost**: a developer cannot send a supervised daemon's log to a file from
  the shell. A test still can, through `startDaemon`.
- **Enforced at**:
  `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` —
  `DEBUG_FILE: undefined`
- **Pinned by**:
  `lib/supervised-daemon.test.js::whatever the environment asks Playwright to log`

### D3: Fit Phase 1 to `main` as it is now

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: follow the plan's figures, taken on PR #379's branch
- **Why**: `main` has since gained the final form of #379, and #395, #400 and
  #404. The phase still holds: the environment is built in the same place, and
  the log does not depend on the Node a daemon runs on. What differs:
  - the warm-up case already allows for a contended start, so its deadline
    stays as it is;
  - the runtime lane goes from 39 to 40 cases, and the unit lane starts from
    265;
  - one more unit case starts two daemons and holds the evidence to the log of
    the one that hangs;
  - the runtime case also checks that no value of the environment, no daemon
    token and no auth header is in the evidence.
- **Cost**: one more unit case of 12 s, beside others as long.
- **Enforced at**:
  - `tasks/test/integration.py` — `_EXPECTED_DESIGN_AUTOMATION_RUNTIME_CASES = 40`
- **Pinned by**:
  `lib/supervised-daemon-cold-start.test.js::a cold start that never finishes carries the launch log of its own daemon alone`

### D4: Print only the two ends of a long stderr

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - print it whole, as the plan did
  - keep the end alone, which loses the `<launching>` line
- **Why**: the log repeats all that Chromium prints, so a browser that hangs
  while it complains could bury the job's log. A launch that never answers
  logs about 2.2 KB, far below the limit. The stderr is already in the test
  process's memory, so printing it waits for neither daemon nor browser.
- **Cost**: the middle of a stderr above 16 000 characters is lost.
- **Enforced at**:
  `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` —
  `const PRINTED_STDERR_END_CHARS = 8000;`
- **Pinned by**: `lib/supervised-daemon.test.js::with only its start and its end when it is longer`

### D5: Read the browser's processes once, when the failure is decided

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - two readings, to see whether CPU time grows
  - a reading outside the cold start too
- **Why**: a starved launch gains so little CPU time that a second reading
  would not show it, and waiting for one would delay the failure. Reading
  after the decision cannot change which failure is reported.
- **Cost**: one instant can catch a slow browser asleep. The 500 ms limit ends
  a slow `ps` with SIGKILL, which a `ps` stuck inside the kernel would not
  obey.
- **Enforced at**:
  `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` —
  `browserProcesses: phase === PHASES.COLD_START && this.#failureIsSeen()`
- **Pinned by**:
  - `lib/supervised-daemon-browser-processes.test.js::read once, with a limit of 500 ms`
  - `lib/supervised-daemon-browser-processes.test.js::or why they could not be read, with the failure it would have been without them`

### D6: Print Chromium's process type, and no other argument

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - no type, as the plan had it, which leaves several lines with one name
  - whole command lines, which can hold a secret
- **Why**: the type tells the GPU process from the network service. A second
  `ps` asks for the command lines of the browser's own processes alone, so the
  command line of no other process is read. Both share the one 500 ms.
- **Cost**: a second `ps` in a failure. If it fails, the lines say `type
  unknown` and the rest stands.
- **Enforced at**:
  `skills/design/inventory-design/scripts/playwright/browser-processes.js` —
  `function chromiumTypesOf(`
- **Pinned by**:
  - `lib/browser-processes.test.js::are described from what ps prints on macOS, without their arguments or any other process`
  - `lib/browser-processes.test.js::are described without their types when reading the types uses up the limit`

### D7: Name each state in words, and show the elapsed time

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the bare letters, as the plan had it; a verdict of slow or
  stuck, which one reading cannot support
- **Why**: the state is what tells slow from stuck, so a reader should not need
  the manual of `ps`. CPU time means little without the time it was used in.
- **Cost**: longer lines.
- **Enforced at**:
  `skills/design/inventory-design/scripts/playwright/browser-processes.js` —
  `R: 'running or ready to run',`
- **Pinned by**: `lib/browser-processes.test.js::are described from what ps prints on Linux`

### D8: Test both forms of `ps` with recorded output

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the real `ps` alone, as the plan had it
- **Why**: each system then checks the other's form. The recordings are of
  Chromium launches that never heard Playwright, on macOS and in a Linux
  container with procps 4.0.4, cut short and with made-up neighbours added.
  Two cases still run the system's own `ps`.
- **Cost**: a recording can grow old.
- **Enforced at**:
  `skills/design/inventory-design/scripts/playwright/lib/browser-processes.test.js` —
  `const ON_LINUX = {`
- **Pinned by**: `lib/browser-processes.test.js::are read by this system's own ps`

### D9: Leave an uninterruptible wait unsettled

- **Decided in**: review of the code
- **Status**: active; changes what Phase 2 says about `D` and `U`
- **Alternatives**: read it as a wait for a disk, and so as slow, as the plan
  did
- **Why**: `ps` says only that the wait cannot be interrupted. A browser stuck
  inside the kernel looks the same as one that waits for a disk.
- **Cost**: such a reading does not tell slow from stuck.
- **Enforced at**:
  `skills/design/inventory-design/scripts/playwright/browser-processes.js` —
  `const UNINTERRUPTIBLE = `
- **Pinned by**: `lib/browser-processes.test.js::say no more than ps does of the state U`

### D10: Kill a wedged browser from the process ids alone

- **Decided in**: review of the code
- **Status**: active
- **Alternatives**: one table for the evidence and for the kill
- **Why**: a `ps` that refuses a display column, as BusyBox refuses `state`,
  would leave the wedged browser running without a word.
- **Cost**: two lists of columns.
- **Enforced at**:
  `skills/design/inventory-design/scripts/playwright/browser-processes.js` —
  `export function readProcessAncestry(`
- **Pinned by**: `lib/supervised-daemon.test.js::takes its browser's processes with it`

### D11: Read no processes once the test is aborted

- **Decided in**: review of the code
- **Status**: active
- **Alternatives**: read them for every failure before the supervision ends
- **Why**: when `node --test` ends a test at its own timeout, it reports that
  timeout, and nobody sees the supervisor's failure.
- **Cost**: none known.
- **Enforced at**:
  `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` —
  `return !this.#closure && !this.#options.signal?.aborted;`
- **Pinned by**: `lib/supervised-daemon-browser-processes.test.js::when the test is aborted, because nobody sees that failure`

### D12: Report an annotation that cannot be written, in one shared place

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - let the error end the task, as `annotate` does
  - a second copy of the `try` in the dev build's retry
- **Why**: a warning that fails nothing must not fail the lane when the
  runner's disk refuses it.
- **Cost**: a lost annotation shows only in the step's log.
- **Enforced at**: `tasks/shared/workflow_annotations.py` —
  `def annotate_or_report(`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_workflow_annotations.py::test_an_annotation_that_cannot_be_written_is_reported_on_stderr`
  - `tests/unit/tasks/test_design_automation_cold_starts.py::test_a_warning_that_cannot_be_written_leaves_the_lane_s_result`

### D13: Warn at a median above 10 s, not at one slow cold start

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - warn at the slowest cold start, which one contended launch would trip
  - fail the lane
- **Why**: the medians of the 32 macOS jobs read were 1.9 to 4.4 s even when
  one of their cold starts took over 20 s. The threshold is more than twice
  the highest of them and a third of the cold-start bound.
- **Cost**: a slowdown that stays below 10 s is not reported.
- **Enforced at**: `tasks/test/cold_starts.py` —
  `SLOW_MEDIAN_COLD_START_MS = 10_000`
- **Pinned by**:
  - `tests/unit/tasks/test_design_automation_cold_starts.py::test_a_slow_median_cold_start_warns_once_and_the_lane_passes`
  - `tests/unit/tasks/test_design_automation_cold_starts.py::test_no_warning_is_raised_after`

### D14: Judge only unfiltered runs, before the lane's result

- **Decided in**: plan
- **Status**: active
- **Alternatives**: judge every run, or only one that passed
- **Why**: the median of one or two cold starts says little about the runner,
  and a slow runner is worth knowing about most when a test has failed.
- **Cost**: a developer who filters the lane sees no warning.
- **Enforced at**: `tasks/test/integration.py` —
  `if not selection.is_filtered:`
- **Pinned by**:
  - `tests/unit/tasks/test_design_automation_cold_starts.py::test_a_lane_that_fails_still_warns_of_a_slow_median`
  - `tests/unit/tasks/test_design_automation_cold_starts.py::test_no_warning_is_raised_after`
