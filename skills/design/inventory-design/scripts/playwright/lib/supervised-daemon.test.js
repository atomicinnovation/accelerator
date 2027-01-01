import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
import { setImmediate, setTimeout as sleep } from 'node:timers/promises';

import { DaemonDeadlinePassed, DaemonSupervisionFailure, superviseDaemons } from '../supervised-daemon.js';
import { PHASES } from '../request-phase-diagnosis.js';
import {
  CONTENTION_ALLOWANCE_MS,
  DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS,
  eventually,
  IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS,
  TIMER_GRANULARITY_MS,
} from './__fixtures__/test-timing.js';
import { isAlive, killSurvivors } from './__fixtures__/daemon-processes.js';
import { readServerInfo } from './state.js';
import { manualClock, recordingClock } from './__fixtures__/supervision-clocks.js';
import { nodeThatRecordsItsLaunches } from './__fixtures__/node-that-records-its-launches.js';
import {
  assertArrivedAtItsBound,
  assertRejectsExactlyAt,
  CASE_TIMEOUT_MS,
  DEADLINE_MS,
  EVALUATION_THAT_NEVER_SETTLES,
  heldAtItsForkFor,
  rejectionApartFromStartUp,
  START_UP_LIMIT_MS,
  STATUS,
  superviseApartFromStartUp,
  supervisedRejection,
  supervisionAgainstTheFakeBrowser,
  WARM_UP,
} from './__fixtures__/supervised-daemons.js';

const DAEMON_ENTRY_POINT = resolve(import.meta.dirname, '../run.js');

async function launchesOfOneDaemon() {
  const dir = mkdtempSync(resolve(tmpdir(), 'supervised-daemon-node-'));
  const recorder = nodeThatRecordsItsLaunches(dir);
  try {
    const daemon = await superviseApartFromStartUp(
      supervisionAgainstTheFakeBrowser({ resolveNode: () => recorder.node }),
      daemons => daemons.startDaemon()
    );
    return {
      namedNode: recorder.node,
      reportedNode: daemon.node,
      firstArguments: recorder.firstArguments(),
      nodeOptions: recorder.nodeOptions(),
    };
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

function fakeBrowserLog() {
  const dir = mkdtempSync(resolve(tmpdir(), 'supervised-daemon-log-'));
  const path = resolve(dir, 'playwright.log');
  return {
    env: { FAKE_PLAYWRIGHT_LOG: path },
    lines: () => (existsSync(path) ? readFileSync(path, 'utf8').split('\n') : []),
    remove: () => rmSync(dir, { recursive: true, force: true }),
  };
}

const SIGKILL_GRACE_MS = 5000;
const WEDGED_CASE_TIMEOUT_MS = DEADLINE_MS + SIGKILL_GRACE_MS + 2 * CONTENTION_ALLOWANCE_MS;
const WEDGED_ON_A_CLOCK_CASE_TIMEOUT_MS = START_UP_LIMIT_MS + 6 * CONTENTION_ALLOWANCE_MS;

function pidsOfTheBrowserIn(log) {
  return log.lines()
    .map(line => line.match(/^browser(?:-helper)?-pid (\d+)$/))
    .filter(Boolean)
    .map(([, pid]) => Number(pid));
}

async function assertAWedgedDaemonEndsExactlyAtItsSigkillGrace(t, log, { env = {}, untilWedgeable = () => {} } = {}) {
  const clock = manualClock();
  const pids = [];
  t.after(() => {
    clock.runOn();
    killSurvivors([...pids, ...pidsOfTheBrowserIn(log)]);
    log.remove();
  });
  const supervision = superviseDaemons(supervisionAgainstTheFakeBrowser({ clock }), async daemons => {
    const daemon = await daemons.startDaemon({ ...log.env, FAKE_PLAYWRIGHT_CLOSE_NEVER_SETTLES: '1', ...env });
    pids.push(daemon.pid);
    await daemon.send(WARM_UP);
    await daemon.send(EVALUATION_THAT_NEVER_SETTLES);
  });
  const hungCommandStarted = eventually(
    () => log.lines().filter(line => line === 'evaluate').length === 2,
    START_UP_LIMIT_MS + CONTENTION_ALLOWANCE_MS,
    'the hung command did not start'
  );
  await Promise.race([hungCommandStarted, supervision]);
  await untilWedgeable();

  const failure = await assertRejectsExactlyAt(clock, DEADLINE_MS, supervision);

  assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
  await eventually(() => log.lines().includes('close'), CONTENTION_ALLOWANCE_MS, 'the daemon did not begin its shutdown');
  clock.advanceBy(SIGKILL_GRACE_MS - 1);
  await sleep(100);
  assert.ok(isAlive(pids[0]), 'the wedged daemon ended before its SIGKILL grace had passed');
  clock.advanceBy(1);
  await eventually(() => !isAlive(pids[0]), CONTENTION_ALLOWANCE_MS, 'the wedged daemon was still running');
}

async function assertAWedgedDaemonTakesItsBrowserWithIt(t) {
  const log = fakeBrowserLog();
  const browserPids = () => pidsOfTheBrowserIn(log);

  await assertAWedgedDaemonEndsExactlyAtItsSigkillGrace(t, log, {
    env: { FAKE_PLAYWRIGHT_BROWSER_PROCESS: '1' },
    untilWedgeable: () =>
      eventually(() => browserPids().length === 2, CONTENTION_ALLOWANCE_MS, "the browser's processes did not start"),
  });

  await eventually(
    () => !browserPids().some(isAlive),
    CONTENTION_ALLOWANCE_MS,
    `the browser's processes ${browserPids().filter(isAlive).join(', ')} outlived the daemon`
  );
}

describe('a supervision settles on time and leaves no daemon behind', { concurrency: true }, () => {
  test('a body that overruns with no daemon wait pending is stopped at the deadline, and can start no daemon after it', { timeout: CASE_TIMEOUT_MS }, async t => {
    const clock = manualClock();
    const pids = [];
    t.after(() => killSurvivors(pids));
    const unhandled = [];
    const recordUnhandled = reason => unhandled.push(reason);
    process.on('unhandledRejection', recordUnhandled);
    const deadlineHasPassed = Promise.withResolvers();
    const bodyEndedOrForked = Promise.withResolvers();
    try {
      const supervision = superviseDaemons(
        supervisionAgainstTheFakeBrowser({
          clock,
          handOffIdentity: (_pipe, pid) => {
            pids.push(pid);
            bodyEndedOrForked.resolve();
          },
        }),
        async daemons => {
          try {
            await deadlineHasPassed.promise;
            await daemons.startDaemon();
          } finally {
            bodyEndedOrForked.resolve();
          }
        }
      );
      const failure = await assertRejectsExactlyAt(clock, DEADLINE_MS, supervision);
      deadlineHasPassed.resolve();
      await bodyEndedOrForked.promise;
      await sleep(100);

      assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
      assert.equal(failure.phase, null);
      assert.match(failure.message, /no daemon wait was pending/);
      assert.equal(pids.length, 0);
      assert.deepEqual(unhandled, []);
    } finally {
      process.off('unhandledRejection', recordUnhandled);
    }
  });

  test('a daemon starts in its own state directory whatever the environment names', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const decoy = mkdtempSync(resolve(tmpdir(), 'supervised-daemon-decoy-'));
    const previous = process.env.ACCELERATOR_PLAYWRIGHT_STATE_DIR;
    process.env.ACCELERATOR_PLAYWRIGHT_STATE_DIR = decoy;
    try {
      await superviseApartFromStartUp(supervisionAgainstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon();
        await daemon.send(STATUS);

        assert.notEqual(daemon.stateDir, decoy);
        assert.ok(existsSync(resolve(daemon.stateDir, 'server-info.json')));
      });

      assert.deepEqual(readdirSync(decoy), []);
    } finally {
      if (previous === undefined) delete process.env.ACCELERATOR_PLAYWRIGHT_STATE_DIR;
      else process.env.ACCELERATOR_PLAYWRIGHT_STATE_DIR = previous;
      rmSync(decoy, { recursive: true, force: true });
    }
  });

  test("a body's own failure is the supervision's failure, and its daemon is stopped", { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const pids = [];
    const thrown = new assert.AssertionError({ message: 'the body disagreed' });
    try {
      const { failure } = await rejectionApartFromStartUp(supervisionAgainstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon();
        pids.push(daemon.pid);
        await daemon.send(WARM_UP);
        throw thrown;
      });

      assert.equal(failure, thrown);
      await eventually(() => !isAlive(pids[0]), CONTENTION_ALLOWANCE_MS, 'the daemon was still running');
    } finally {
      killSurvivors(pids);
    }
  });

  test('a body that rejects with a falsy value fails the supervision with that value', { timeout: CASE_TIMEOUT_MS }, async () => {
    for (const falsy of [undefined, null, 0, '', false]) {
      const { failure } = await supervisedRejection(supervisionAgainstTheFakeBrowser(), async () => {
        throw falsy;
      });

      assert.equal(failure, falsy);
    }
  });

  test('a daemon started in any microtask around a failing branch is stopped or refused', { timeout: CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    const thrown = new Error('a concurrent branch failed');
    const afterHops = hops =>
      Array.from({ length: hops }).reduce(hopped => hopped.then(() => {}), Promise.resolve());
    try {
      for (let hops = 0; hops <= 6; hops += 1) {
        const { failure } = await supervisedRejection(
          supervisionAgainstTheFakeBrowser({ handOffIdentity: (_pipe, pid) => pids.push(pid) }),
          daemons => {
            afterHops(hops).then(() => daemons.startDaemon()).catch(() => {});
            return Promise.reject(thrown);
          }
        );

        assert.equal(failure, thrown);
      }
      await sleep(100);

      await eventually(() => !pids.some(isAlive), CONTENTION_ALLOWANCE_MS, 'a daemon forked after the supervision closed was still running');
    } finally {
      killSurvivors(pids);
    }
  });

  test("a body's result is the supervision's result, and its daemon is stopped", { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const pids = [];
    try {
      const result = await superviseApartFromStartUp(supervisionAgainstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon();
        pids.push(daemon.pid);
        return daemon.send(STATUS);
      });

      assert.equal(result.state, 'running');
      await eventually(() => !isAlive(pids[0]), CONTENTION_ALLOWANCE_MS, 'the daemon was still running');
    } finally {
      killSurvivors(pids);
    }
  });

  test("a supervision's directories are removed once it settles, whether it passes or its deadline does", { timeout: CASE_TIMEOUT_MS + 2 * START_UP_LIMIT_MS }, async () => {
    const passingDirs = [];
    await superviseApartFromStartUp(supervisionAgainstTheFakeBrowser(), async daemons => {
      const daemon = await daemons.startDaemon();
      passingDirs.push(daemon.stateDir, await daemons.tmpDir());
      await daemon.send(STATUS);
    });
    const overrunDirs = [];
    await rejectionApartFromStartUp(supervisionAgainstTheFakeBrowser(), async daemons => {
      const daemon = await daemons.startDaemon();
      overrunDirs.push(daemon.stateDir, await daemons.tmpDir());
      await daemon.send(WARM_UP);
      await daemon.send(EVALUATION_THAT_NEVER_SETTLES);
    });

    for (const dir of [...passingDirs, ...overrunDirs]) {
      await eventually(() => !existsSync(dir), CONTENTION_ALLOWANCE_MS, `${dir} was still present`);
    }
  });

  test('a daemon that goes idle and exits on its own lets the supervision settle', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const result = await superviseApartFromStartUp(
      supervisionAgainstTheFakeBrowser({
        deadlineMs: DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS,
        baseEnv: () => ({
          ACCELERATOR_PLAYWRIGHT_IDLE_MS: String(IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS),
        }),
      }),
      async daemons => {
        const daemon = await daemons.startDaemon();
        await daemon.send(STATUS);
        await eventually(
          () => !isAlive(daemon.pid),
          IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS + CONTENTION_ALLOWANCE_MS,
          'the daemon did not go idle'
        );
        return 'settled';
      }
    );

    assert.equal(result, 'settled');
  });

  test('an aborted test leaves no daemon running, and its browser is closed', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const pids = [];
    const log = fakeBrowserLog();
    const aborting = new AbortController();
    try {
      const { failure } = await rejectionApartFromStartUp(
        supervisionAgainstTheFakeBrowser({ signal: aborting.signal }),
        async daemons => {
          const daemon = await daemons.startDaemon(log.env);
          pids.push(daemon.pid);
          await daemon.send(WARM_UP);
          const waiting = daemon.send(EVALUATION_THAT_NEVER_SETTLES);
          await eventually(() => log.lines().filter(line => line === 'evaluate').length >= 2, CONTENTION_ALLOWANCE_MS, 'the command did not start');
          aborting.abort();
          await waiting;
        }
      );

      assert.ok(!(failure instanceof DaemonDeadlinePassed), failure.stack);
      await eventually(() => !isAlive(pids[0]), CONTENTION_ALLOWANCE_MS, 'the daemon was still running');
      assert.ok(log.lines().includes('close'), log.lines().join('\n'));
    } finally {
      killSurvivors(pids);
      log.remove();
    }
  });

  test('a passed deadline leaves no daemon running, and its browser is closed', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const pids = [];
    const log = fakeBrowserLog();
    try {
      const { failure } = await rejectionApartFromStartUp(supervisionAgainstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon(log.env);
        pids.push(daemon.pid);
        await daemon.send(WARM_UP);
        await daemon.send(EVALUATION_THAT_NEVER_SETTLES);
      });

      assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
      await eventually(() => !isAlive(pids[0]), CONTENTION_ALLOWANCE_MS, 'the daemon was still running');
      assert.ok(log.lines().includes('close'), log.lines().join('\n'));
    } finally {
      killSurvivors(pids);
      log.remove();
    }
  });

  test(
    'a daemon wedged in its shutdown neither delays the deadline nor survives it',
    { timeout: WEDGED_ON_A_CLOCK_CASE_TIMEOUT_MS },
    t => assertAWedgedDaemonEndsExactlyAtItsSigkillGrace(t, fakeBrowserLog())
  );

  test(
    "a daemon wedged in its shutdown takes its browser's processes with it when it is killed",
    { timeout: WEDGED_ON_A_CLOCK_CASE_TIMEOUT_MS },
    assertAWedgedDaemonTakesItsBrowserWithIt
  );
});

describe('a wedged daemon killed where ps knows no process state', () => {
  test("takes its browser's processes with it", { timeout: WEDGED_ON_A_CLOCK_CASE_TIMEOUT_MS }, async t => {
    const dir = mkdtempSync(resolve(tmpdir(), 'supervised-daemon-ps-'));
    const inherited = process.env.PATH;
    writeFileSync(
      resolve(dir, 'ps'),
      `#!/bin/sh\ncase "$*" in *state=*) exit 1 ;; esac\nPATH='${inherited}' exec ps "$@"\n`,
      { mode: 0o755 }
    );
    process.env.PATH = `${dir}:${inherited}`;
    try {
      await assertAWedgedDaemonTakesItsBrowserWithIt(t);
    } finally {
      process.env.PATH = inherited;
      rmSync(dir, { recursive: true, force: true });
    }
  });
});

describe('a supervised daemon runs on the Node its suite names', () => {
  test('a daemon starts once, on the named Node', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const { firstArguments } = await launchesOfOneDaemon();
    assert.deepEqual(firstArguments, [DAEMON_ENTRY_POINT]);
  });

  test('a daemon says which Node it was started on', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const { namedNode, reportedNode } = await launchesOfOneDaemon();
    assert.equal(reportedNode, namedNode);
  });

  test("the test runner's NODE_OPTIONS do not reach the named Node", { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const inherited = process.env.NODE_OPTIONS;
    process.env.NODE_OPTIONS = '--no-warnings';
    try {
      const { nodeOptions } = await launchesOfOneDaemon();
      assert.deepEqual(nodeOptions, ['']);
    } finally {
      if (inherited === undefined) delete process.env.NODE_OPTIONS;
      else process.env.NODE_OPTIONS = inherited;
    }
  });

  test("no option of the test runner's Node reaches the named Node", { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    process.execArgv.push('--no-warnings');
    try {
      const { firstArguments } = await launchesOfOneDaemon();
      assert.deepEqual(firstArguments, [DAEMON_ENTRY_POINT]);
    } finally {
      process.execArgv.pop();
    }
  });
});

describe("a supervised daemon logs its browser's launch to its stderr", () => {
  test('whatever the environment asks Playwright to log', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const elsewhere = mkdtempSync(resolve(tmpdir(), 'supervised-daemon-debug-'));
    const inherited = { DEBUG: process.env.DEBUG, DEBUG_FILE: process.env.DEBUG_FILE };
    Object.assign(process.env, { DEBUG: 'pw:protocol', DEBUG_FILE: resolve(elsewhere, 'debug.log') });
    try {
      await superviseApartFromStartUp(supervisionAgainstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon();
        await daemon.send(WARM_UP);
        await eventually(
          () => daemon.stderr().includes('pw:browser <launching>'),
          CONTENTION_ALLOWANCE_MS,
          "the browser's launch was not logged"
        );
      });
    } finally {
      for (const [variable, value] of Object.entries(inherited)) {
        if (value === undefined) delete process.env[variable];
        else process.env[variable] = value;
      }
      rmSync(elsewhere, { recursive: true, force: true });
    }
  });
});

describe("a failure prints its daemon's stderr", () => {
  function failureCarrying(stderr) {
    return new DaemonSupervisionFailure('failed', {
      evidence: { wait: 'waiting', serverStopped: null, stderr },
    });
  }

  test('whole, up to its longest', () => {
    const longest = 'x'.repeat(16000);

    assert.ok(failureCarrying(longest).message.endsWith(`daemon stderr:\n  ${longest}`));
  });

  test('with only its start and its end when it is longer', () => {
    const { message } = failureCarrying(`<launching>${'x'.repeat(16000)}<launched>`);

    assert.match(message, /\n {2}<launching>x+\n {2}\[21 characters left out\]\n {2}x+<launched>$/);
  });
});

describe('a supervised command reports the cold start it paid', { concurrency: true }, () => {
  test('a cold command reports one cold start, and a warm one none', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const launchMs = 300;
    const coldStarts = [];
    await superviseApartFromStartUp(
      supervisionAgainstTheFakeBrowser({
        deadlineMs: DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + launchMs,
        onColdStart: coldStart => coldStarts.push(coldStart),
      }),
      async daemons => {
        const daemon = await daemons.startDaemon({ FAKE_PLAYWRIGHT_LAUNCH_MS: String(launchMs) });
        await daemon.send(WARM_UP);
        await daemon.send(WARM_UP);
      }
    );

    assert.equal(coldStarts.length, 1, JSON.stringify(coldStarts));
    const [{ totalMs, loadMs, launchMs: launched, pageSetupMs }] = coldStarts;
    assert.ok(launched >= launchMs - TIMER_GRANULARITY_MS, JSON.stringify(coldStarts));
    assert.equal(totalMs, loadMs + launched + pageSetupMs);
  });

  test('a command whose browser acquisition timed out reports no cold start', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const budget = 500;
    const coldStarts = [];
    let answer;
    await superviseApartFromStartUp(
      supervisionAgainstTheFakeBrowser({
        deadlineMs: DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + budget,
        onColdStart: coldStart => coldStarts.push(coldStart),
      }),
      async daemons => {
        const daemon = await daemons.startDaemon({
          ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS: String(budget),
          FAKE_PLAYWRIGHT_LAUNCH_MS: '1500',
          FAKE_PLAYWRIGHT_SLOW_LAUNCHES: '1',
        });
        answer = await daemon.send(WARM_UP);
      }
    );

    assert.equal(answer.error, 'browser-acquisition-timeout', JSON.stringify(answer));
    assert.deepEqual(coldStarts, []);
  });
});

describe("a supervision's timing", { concurrency: true }, () => {
  const DEADLINE_NO_START_UP_REACHES_MS = CASE_TIMEOUT_MS;
  const neverEnding = () => new Promise(() => {});

  async function timersOfAPassingSupervision(options) {
    const clock = recordingClock();
    const { stateDir } = await superviseDaemons(
      supervisionAgainstTheFakeBrowser({
        deadlineMs: DEADLINE_NO_START_UP_REACHES_MS,
        clock,
        ...options,
      }),
      daemons => daemons.startDaemon()
    );
    await eventually(
      () => !existsSync(stateDir),
      5000 + CONTENTION_ALLOWANCE_MS,
      'the daemon had not gone'
    );
    return clock.timers();
  }

  function delaysOf(kind, timers) {
    return timers.filter(timer => timer.kind === kind).map(({ delayMs }) => delayMs);
  }

  test('a supervision arms its deadline on the clock it is given', { timeout: CASE_TIMEOUT_MS }, async () => {
    const clock = manualClock();
    const failure = await assertRejectsExactlyAt(
      clock,
      DEADLINE_MS,
      superviseDaemons(supervisionAgainstTheFakeBrowser({ clock }), neverEnding)
    );

    assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
  });

  test("a supervision polls for its daemon's start-up on its clock, and clears what it armed", { timeout: WEDGED_CASE_TIMEOUT_MS }, async () => {
    const timers = await timersOfAPassingSupervision();

    assert.deepEqual(delaysOf('interval', timers), [25]);
    assert.deepEqual(timers.filter(({ ended }) => !ended), []);
  });

  test('stopping a daemon arms its kill at the SIGKILL grace it is given', { timeout: WEDGED_CASE_TIMEOUT_MS }, async () => {
    const timers = await timersOfAPassingSupervision({ sigkillGraceMs: 700 });

    assert.ok(delaysOf('timeout', timers).includes(700), JSON.stringify(timers));
  });

  test('stopping a daemon arms its kill five seconds after SIGTERM unless the grace is shortened', { timeout: 2 * WEDGED_CASE_TIMEOUT_MS }, async () => {
    for (const unshortened of [{}, { sigkillGraceMs: 9000 }]) {
      const delays = delaysOf('timeout', await timersOfAPassingSupervision(unshortened));

      assert.ok(delays.includes(5000), JSON.stringify(delays));
      assert.ok(!delays.includes(9000), JSON.stringify(delays));
    }
  });

  test('a SIGKILL grace that is not a positive whole number is refused before any daemon starts', () => {
    for (const [sigkillGraceMs, described] of [
      [0, '0 (number)'],
      [-1, '-1 (number)'],
      [1.5, '1.5 (number)'],
      ['500', "'500' (string)"],
      [NaN, 'NaN (number)'],
    ]) {
      let exercised = false;
      assert.throws(
        () => {
          superviseDaemons(supervisionAgainstTheFakeBrowser({ sigkillGraceMs }), async () => {
            exercised = true;
          });
        },
        {
          name: 'TypeError',
          message: `a SIGKILL grace must be a positive whole number of milliseconds, got ${described}`,
        }
      );
      assert.ok(!exercised, `the body ran with a grace of ${described}`);
    }
  });

  test('a supervision given no clock arms its timers on the real ones', { timeout: CASE_TIMEOUT_MS }, async () => {
    const { afterMs } = await supervisedRejection(
      supervisionAgainstTheFakeBrowser({ deadlineMs: 300 }),
      neverEnding
    );

    assertArrivedAtItsBound(afterMs, 300);
  });
});

describe('a supervision timed apart from start-up', { concurrency: true }, () => {
  const deadlineMs = 500;
  const SLOWER_THAN_THE_DEADLINE_MS = 1000;

  test('a daemon that starts more slowly than the deadline does not spend it', { timeout: CASE_TIMEOUT_MS }, async () => {
    const daemon = await superviseApartFromStartUp(
      supervisionAgainstTheFakeBrowser({ deadlineMs, handOffIdentity: heldAtItsForkFor(SLOWER_THAN_THE_DEADLINE_MS) }),
      daemons => daemons.startDaemon()
    );

    assert.ok(daemon.info.url);
  });

  test('two daemons starting at once hold the clock until both have started', { timeout: CASE_TIMEOUT_MS }, async () => {
    const handOffs = [1, 2].map(turn => heldAtItsForkFor(turn * SLOWER_THAN_THE_DEADLINE_MS));
    const daemons = await superviseApartFromStartUp(
      supervisionAgainstTheFakeBrowser({ deadlineMs, handOffIdentity: (pipe, pid) => handOffs.shift()(pipe, pid) }),
      ({ startDaemon }) => Promise.all([startDaemon(), startDaemon()])
    );

    assert.ok(daemons.every(({ info }) => info.url));
  });

  test('the deadline still passes once the daemon has started', { timeout: CASE_TIMEOUT_MS }, async () => {
    const { failure, afterMs } = await rejectionApartFromStartUp(
      supervisionAgainstTheFakeBrowser({ deadlineMs, handOffIdentity: heldAtItsForkFor(SLOWER_THAN_THE_DEADLINE_MS) }),
      async daemons => {
        const daemon = await daemons.startDaemon();
        await daemon.send(EVALUATION_THAT_NEVER_SETTLES);
      }
    );

    assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
    assert.notEqual(failure.phase, PHASES.START_UP, failure.message);
    assertArrivedAtItsBound(afterMs, deadlineMs);
  });

  test('a daemon that never starts is named in start-up at the start-up limit, and is stopped', { timeout: CASE_TIMEOUT_MS }, async t => {
    const pids = [];
    t.after(() => killSurvivors(pids));

    const { failure } = await rejectionApartFromStartUp(
      supervisionAgainstTheFakeBrowser({
        startUpLimitMs: 200,
        sigkillGraceMs: 200,
        handOffIdentity: (_pipe, pid) => {
          pids.push(pid);
          process.kill(pid, 'SIGSTOP');
        },
      }),
      daemons => daemons.startDaemon()
    );

    assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
    assert.equal(failure.phase, PHASES.START_UP);
    await eventually(() => !pids.some(isAlive), CONTENTION_ALLOWANCE_MS, 'the unstarted daemon was still running');
  });
});

describe('a supervision timed apart from start-up, in a test process that is held', () => {
  test('a daemon that starts while nothing else can run has started in time', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const startUpLimitMs = 1000;
    let stateDir;

    async function letTheIdentityLeaveThisProcess() {
      for (let turn = 0; turn < 5; turn += 1) await setImmediate();
    }

    function holdTheEventLoopPastTheLimit() {
      const limitPassesAt = Date.now() + startUpLimitMs;
      const givenUpAt = limitPassesAt + START_UP_LIMIT_MS;
      const hasStarted = () => Boolean(readServerInfo(stateDir)?.url);
      while (Date.now() <= limitPassesAt || (!hasStarted() && Date.now() < givenUpAt));
    }

    const daemon = await superviseApartFromStartUp(
      supervisionAgainstTheFakeBrowser({
        startUpLimitMs,
        baseEnv: dir => {
          stateDir = dir;
          return {};
        },
      }),
      async daemons => {
        const starting = daemons.startDaemon();
        await letTheIdentityLeaveThisProcess();
        holdTheEventLoopPastTheLimit();
        return starting;
      }
    );

    assert.ok(daemon.info.url);
  });
});
