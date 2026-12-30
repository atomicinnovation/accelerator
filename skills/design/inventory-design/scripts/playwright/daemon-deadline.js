export const COLD_START_CHECK_INTERVAL_MS = 250;

const isRunning = coldStart => coldStart.running;

function spentTogether(coldStarts) {
  return coldStarts.reduce((total, { spentMs }) => total + Math.max(0, spentMs), 0);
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
