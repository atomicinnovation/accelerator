import assert from 'node:assert/strict';

import { superviseDaemons } from '../../supervised-daemon.js';
import { BROWSER_THAT_EVALUATES_IN_NODE, CONTENTION_ALLOWANCE_MS, TIMER_GRANULARITY_MS } from './test-timing.js';

export const DEADLINE_MS = 6000;
export const CASE_TIMEOUT_MS = DEADLINE_MS + 2 * CONTENTION_ALLOWANCE_MS;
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

export async function supervisedRejection(options, exercise) {
  const startedAt = Date.now();
  try {
    await superviseDaemons(options, exercise);
  } catch (failure) {
    return { failure, afterMs: Date.now() - startedAt };
  }
  assert.fail('the supervision settled without rejecting');
}

export function assertArrivedAtItsBound(afterMs, boundMs) {
  assert.ok(
    afterMs >= boundMs - TIMER_GRANULARITY_MS && afterMs <= boundMs + CONTENTION_ALLOWANCE_MS,
    `the rejection arrived after ${afterMs}ms, expected about ${boundMs}ms`
  );
}
