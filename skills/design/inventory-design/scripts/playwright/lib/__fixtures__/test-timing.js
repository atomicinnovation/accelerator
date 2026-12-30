import { resolve } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';

export const TIMER_GRANULARITY_MS = 50;
export const CONTENTION_ALLOWANCE_MS = 5000;
export const IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS = 2000;

export const BROWSER_THAT_EVALUATES_IN_NODE = resolve(
  import.meta.dirname,
  'playwright-that-evaluates-in-node'
);

export async function eventually(observe, ms, description) {
  const deadline = Date.now() + ms;
  while (Date.now() < deadline) {
    const observed = observe();
    if (observed) return observed;
    await sleep(25);
  }
  throw new Error(`${description} within ${ms}ms`);
}
