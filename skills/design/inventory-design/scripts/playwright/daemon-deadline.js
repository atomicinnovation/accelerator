import { recordOfRequest } from './request-phase-diagnosis.js';

export const COLD_START_CHECK_INTERVAL_MS = 250;

export function coldStartSpentBy(record, requestId, now) {
  const {
    playwright_load_began_at_ms: began,
    page_ready_at_ms: pageReady,
    response_sent_at_ms: answered,
  } = recordOfRequest(record, requestId) ?? {};
  if (began === undefined) return { spentMs: 0, running: false };
  const ended = pageReady ?? answered;
  return { spentMs: (ended ?? now) - began, running: ended === undefined };
}

const isRunning = coldStart => coldStart.running;

function spentTogether(coldStarts) {
  return coldStarts.reduce((total, { spentMs }) => total + spentMs, 0);
}

export class DaemonDeadline {
  #startedAtMs;
  #deadlineMs;
  #coldStartBoundMs;

  constructor({ startedAtMs, deadlineMs, coldStartBoundMs }) {
    this.#startedAtMs = startedAtMs;
    this.#deadlineMs = deadlineMs;
    this.#coldStartBoundMs = coldStartBoundMs;
  }

  extensionMs(coldStarts) {
    return Math.min(spentTogether(coldStarts), this.#coldStartBoundMs);
  }

  timeLeftMs(coldStarts, now) {
    return this.#startedAtMs + this.#deadlineMs + this.extensionMs(coldStarts) - now;
  }

  outlastedItsBound(coldStarts) {
    return this.#isExtensible() && coldStarts.some(isRunning) && this.#boundLeftMs(coldStarts) === 0;
  }

  nextCheckInMs(coldStarts, now) {
    const checks = [this.timeLeftMs(coldStarts, now)];
    if (this.#boundLeftMs(coldStarts) > 0) checks.push(this.#boundLeftMs(coldStarts));
    if (this.#isExtensible() && coldStarts.some(isRunning)) checks.push(COLD_START_CHECK_INTERVAL_MS);
    return Math.max(1, Math.min(...checks));
  }

  describe(coldStarts) {
    const deadline = `daemon deadline of ${this.#deadlineMs}ms`;
    if (!this.#isExtensible()) return deadline;
    return `${deadline}, extended by ${this.extensionMs(coldStarts)}ms of cold start (bound ${this.#coldStartBoundMs}ms)`;
  }

  #isExtensible() {
    return this.#coldStartBoundMs > 0;
  }

  #boundLeftMs(coldStarts) {
    return this.#coldStartBoundMs - this.extensionMs(coldStarts);
  }
}
