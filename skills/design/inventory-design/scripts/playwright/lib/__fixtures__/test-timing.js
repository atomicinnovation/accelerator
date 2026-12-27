import { resolve } from 'node:path';

export const TIMER_GRANULARITY_MS = 50;
export const CONTENTION_ALLOWANCE_MS = 5000;

export const BROWSER_THAT_EVALUATES_IN_NODE = resolve(
  import.meta.dirname,
  'playwright-that-evaluates-in-node'
);
