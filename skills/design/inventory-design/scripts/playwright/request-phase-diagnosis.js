import { REQUEST_PHASES_FILE, SERVER_INFO_FILE } from './lib/state.js';

export const PHASES = Object.freeze({
  START_UP: 'start-up',
  UNRECORDED: 'unrecorded',
  COLD_START: 'cold-start',
  COMMAND: 'command',
  REPLY: 'reply',
});

export function recordOfRequest(record, requestId) {
  return record?.request_id === requestId ? record : null;
}

const stamped = field => field !== undefined;

export function phaseAwaited({ startedUp, record, requestId }) {
  if (!startedUp) return PHASES.START_UP;
  const awaited = recordOfRequest(record, requestId);
  if (!awaited) return PHASES.UNRECORDED;
  if (stamped(awaited.response_sent_at_ms)) return PHASES.REPLY;
  if (stamped(awaited.playwright_load_began_at_ms) && !stamped(awaited.page_ready_at_ms)) {
    return PHASES.COLD_START;
  }
  return PHASES.COMMAND;
}

export function coldStartOf(record, requestId) {
  const awaited = recordOfRequest(record, requestId);
  if (!awaited) return null;
  const {
    playwright_load_began_at_ms: loadBegan,
    browser_launch_began_at_ms: launchBegan,
    browser_launched_at_ms: launched,
    page_ready_at_ms: pageReady,
  } = awaited;
  if (![loadBegan, launchBegan, launched, pageReady].every(stamped)) return null;
  return {
    totalMs: pageReady - loadBegan,
    loadMs: launchBegan - loadBegan,
    launchMs: launched - launchBegan,
    pageSetupMs: pageReady - launched,
  };
}

export function coldStartSpentBy(record, requestId, now) {
  const {
    playwright_load_began_at_ms: began,
    page_ready_at_ms: pageReady,
    response_sent_at_ms: answered,
  } = recordOfRequest(record, requestId) ?? {};
  if (!stamped(began)) return { spentMs: 0, running: false };
  const ended = pageReady ?? answered;
  return { spentMs: (ended ?? now) - began, running: !stamped(ended) };
}

export function describeColdStart({ totalMs, loadMs, launchMs, pageSetupMs }) {
  return `cold start ${totalMs}ms (playwright-core load ${loadMs}ms, launch ${launchMs}ms, page setup ${pageSetupMs}ms)`;
}

function describeColdStartInProgress(awaited, agoSince) {
  if (stamped(awaited.browser_launched_at_ms)) {
    return `launched Chromium ${agoSince(awaited.browser_launched_at_ms)} and its page is not yet set up`;
  }
  if (stamped(awaited.browser_launch_began_at_ms)) {
    return `began launching Chromium ${agoSince(awaited.browser_launch_began_at_ms)} and has not finished`;
  }
  return `began loading playwright-core ${agoSince(awaited.playwright_load_began_at_ms)} and has not finished`;
}

export function describeWait({ phase, record, requestId, pid, now }) {
  if (phase === PHASES.START_UP) {
    return `daemon ${pid} has not written ${SERVER_INFO_FILE}`;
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
    return `${request} ${describeColdStartInProgress(awaited, agoSince)}`;
  }
  return `${request} was received ${agoSince(awaited.received_at_ms)} and has not been answered`;
}
