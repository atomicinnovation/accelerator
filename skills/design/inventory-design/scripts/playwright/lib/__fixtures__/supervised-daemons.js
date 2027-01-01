import assert from 'node:assert/strict';
import { setImmediate } from 'node:timers/promises';

import { superviseDaemons } from '../../supervised-daemon.js';
import { isAlive } from './daemon-processes.js';
import { manualClock } from './supervision-clocks.js';
import { BROWSER_THAT_EVALUATES_IN_NODE, CONTENTION_ALLOWANCE_MS, TIMER_GRANULARITY_MS } from './test-timing.js';

export const DEADLINE_MS = 6000;
export const CASE_TIMEOUT_MS = DEADLINE_MS + 2 * CONTENTION_ALLOWANCE_MS;
export const START_UP_LIMIT_MS = 2 * CONTENTION_ALLOWANCE_MS;
const TEST_TOKEN = 'supervisortokensupervisortoken00';

export const WARM_UP = { protocol: 1, command: 'evaluate', expression: '0' };
export const EVALUATION_THAT_NEVER_SETTLES = {
  protocol: 1,
  command: 'evaluate',
  expression: 'new Promise(() => {})',
};
export const STATUS = { protocol: 1, command: 'daemon-status' };
export const LAUNCH_THAT_NEVER_RETURNS = { FAKE_PLAYWRIGHT_LAUNCH_MS: '600000' };

export function supervisionAgainstTheFakeBrowser(options = {}) {
  return {
    deadlineMs: DEADLINE_MS,
    token: TEST_TOKEN,
    tmpPrefix: 'supervised-daemon-',
    resolveNode: () => process.execPath,
    resolveRuntime: () => ({ ACCELERATOR_PLAYWRIGHT_NS_ROOT: BROWSER_THAT_EVALUATES_IN_NODE }),
    baseEnv: () => ({ ACCELERATOR_PLAYWRIGHT_IDLE_MS: '20000' }),
    readBrowserWait: () => [],
    ...options,
  };
}

// An identity handed over late would delay the start-up too, but on macOS a
// daemon that already waits for it is now and then never woken from that read.
export function heldAtItsForkFor(delayMs) {
  return (pipe, pid) => {
    process.kill(pid, 'SIGSTOP');
    pipe.end(`${pid}\n1700000000\np\n${TEST_TOKEN}\n`);
    setTimeout(() => {
      if (isAlive(pid)) process.kill(pid, 'SIGCONT');
    }, delayMs);
  };
}

export async function supervisedRejection(options, exercise) {
  const startedAt = Date.now();
  try {
    await superviseDaemons(options, exercise);
  } catch (failure) {
    return { failure, afterMs: Date.now() - startedAt };
  }
  assert.fail('the supervision settled without rejecting');
}

function standingStillForStartUps(clock, { startUpLimitMs = START_UP_LIMIT_MS, ...options }, exercise) {
  const { deadlineMs, coldStartBoundMs = 0 } = options;
  let startsUnderWay = 0;
  let limit;

  function passTheDeadline() {
    clock.advanceBy(deadlineMs + coldStartBoundMs);
    clock.runOn();
  }

  async function startDaemon(start, env) {
    if (startsUnderWay === 0) {
      clock.standStill();
      limit = setTimeout(passTheDeadline, startUpLimitMs);
    }
    startsUnderWay += 1;
    try {
      return await start(env);
    } finally {
      startsUnderWay -= 1;
      if (startsUnderWay === 0) {
        clearTimeout(limit);
        clock.runOn();
      }
    }
  }

  clock.runOn();
  return [
    { ...options, clock },
    daemons => exercise({ ...daemons, startDaemon: env => startDaemon(daemons.startDaemon, env) }),
  ];
}

export function superviseApartFromStartUp(options, exercise, clock = manualClock()) {
  return superviseDaemons(...standingStillForStartUps(clock, options, exercise));
}

export async function rejectionApartFromStartUp(options, exercise) {
  const clock = manualClock();
  const { failure } = await supervisedRejection(...standingStillForStartUps(clock, options, exercise));
  return { failure, afterMs: clock.monotonicNow() };
}

export function assertArrivedAtItsBound(afterMs, boundMs) {
  assert.ok(
    afterMs >= boundMs - TIMER_GRANULARITY_MS && afterMs <= boundMs + CONTENTION_ALLOWANCE_MS,
    `the rejection arrived after ${afterMs}ms, expected about ${boundMs}ms`
  );
}

export async function assertRejectsExactlyAt(clock, boundMs, supervision) {
  let outcome = null;
  supervision.then(
    () => { outcome = { passed: true }; },
    failure => { outcome = { failure }; }
  );
  clock.advanceBy(boundMs - 1);
  await setImmediate();
  assert.equal(outcome, null, `the supervision settled before ${boundMs}ms`);
  clock.advanceBy(1);
  await setImmediate();
  assert.ok(outcome, `the supervision was still pending at ${boundMs}ms`);
  assert.ok(!outcome.passed, 'the supervision settled without rejecting');
  return outcome.failure;
}
