import { REQUEST_PHASES_FILE } from './lib/state.js';

export const PHASES = Object.freeze({
  START_UP: 'start-up',
  COLD_START: 'cold-start',
  COMMAND: 'command',
  REPLY: 'reply',
});

function recordOfRequest(record, requestId) {
  return record?.request_id === requestId ? record : null;
}

export function phaseAwaited({ startedUp, record, requestId }) {
  if (!startedUp) return PHASES.START_UP;
  const awaited = recordOfRequest(record, requestId);
  if (awaited?.response_sent_at_ms !== undefined) return PHASES.REPLY;
  if (
    awaited?.browser_launch_began_at_ms !== undefined &&
    awaited.page_ready_at_ms === undefined
  ) {
    return PHASES.COLD_START;
  }
  return PHASES.COMMAND;
}

export function coldStartOf(record, requestId) {
  const awaited = recordOfRequest(record, requestId);
  if (!awaited) return null;
  const {
    browser_launch_began_at_ms: launchBegan,
    browser_launched_at_ms: launched,
    page_ready_at_ms: pageReady,
  } = awaited;
  if ([launchBegan, launched, pageReady].includes(undefined)) return null;
  return {
    totalMs: pageReady - launchBegan,
    launchMs: launched - launchBegan,
    pageSetupMs: pageReady - launched,
  };
}

export function describeColdStart({ totalMs, launchMs, pageSetupMs }) {
  return `cold start ${totalMs}ms (launch ${launchMs}ms, page setup ${pageSetupMs}ms)`;
}

export function describeWait({ phase, record, requestId, pid, now }) {
  if (phase === PHASES.START_UP) {
    return `daemon ${pid} has not written server-info.json`;
  }
  const awaited = recordOfRequest(record, requestId);
  if (!awaited) {
    return `request ${requestId} has no record in ${REQUEST_PHASES_FILE}`;
  }
  const request = `request ${requestId} (${awaited.command})`;
  const agoSince = stampedAt => `${now - stampedAt}ms ago`;
  if (phase === PHASES.REPLY) {
    return `${request} was answered ${agoSince(awaited.response_sent_at_ms)} and the answer has not arrived`;
  }
  if (phase === PHASES.COLD_START) {
    return `${request} began launching Chromium ${agoSince(awaited.browser_launch_began_at_ms)} and has not finished`;
  }
  return `${request} was received ${agoSince(awaited.received_at_ms)} and has not been answered`;
}
