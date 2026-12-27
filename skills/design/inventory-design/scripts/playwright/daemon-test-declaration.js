import { test as nodeTest } from 'node:test';

import { describeColdStart } from './request-phase-diagnosis.js';
import { superviseDaemons } from './supervised-daemon.js';

export const DIAGNOSIS_ALLOWANCE_MS = 1000;

export function daemonTestsAgainst(config, { test } = { test: nodeTest }) {
  return function daemonTest(name, { timeout, ...options }, exercise) {
    if (!(Number.isFinite(timeout) && timeout > DIAGNOSIS_ALLOWANCE_MS)) {
      throw new Error(
        `daemon test "${name}" needs a timeout greater than its ${DIAGNOSIS_ALLOWANCE_MS}ms diagnosis allowance, got ${timeout}`
      );
    }
    return test(name, { timeout, ...options }, t =>
      superviseDaemons(
        {
          ...config,
          deadlineMs: timeout - DIAGNOSIS_ALLOWANCE_MS,
          signal: t.signal,
          onColdStart: coldStart => t.diagnostic(describeColdStart(coldStart)),
        },
        exercise
      )
    );
  };
}
