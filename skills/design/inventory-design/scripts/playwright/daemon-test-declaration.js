import { test as nodeTest } from 'node:test';

import { describeColdStart } from './request-phase-diagnosis.js';
import { superviseDaemons } from './supervised-daemon.js';

export const DIAGNOSIS_ALLOWANCE_MS = 1000;
export const COLD_START_BOUND_MS = 32000;

function refuseATimeoutWithNoRoomToDiagnose(name, timeout) {
  if (Number.isFinite(timeout) && timeout > DIAGNOSIS_ALLOWANCE_MS) return;
  throw new Error(
    `daemon test "${name}" needs a timeout greater than its ${DIAGNOSIS_ALLOWANCE_MS}ms diagnosis allowance, got ${timeout}`
  );
}

export function daemonTestsAgainst(
  { coldStartBoundMs = COLD_START_BOUND_MS, ...config },
  { test = nodeTest } = {}
) {
  return function daemonTest(name, { timeout, ...options }, exercise) {
    refuseATimeoutWithNoRoomToDiagnose(name, timeout);
    return test(name, { timeout: timeout + coldStartBoundMs, ...options }, t =>
      superviseDaemons(
        {
          ...config,
          deadlineMs: timeout - DIAGNOSIS_ALLOWANCE_MS,
          coldStartBoundMs,
          signal: t.signal,
          onColdStart: coldStart => t.diagnostic(describeColdStart(coldStart)),
        },
        exercise
      )
    );
  };
}
