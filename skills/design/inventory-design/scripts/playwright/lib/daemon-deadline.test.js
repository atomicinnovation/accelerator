import { describe, test } from 'node:test';
import assert from 'node:assert/strict';

import { COLD_START_CHECK_INTERVAL_MS, DaemonDeadline } from '../daemon-deadline.js';

const STARTED_AT_MS = 1000;
const NO_COLD_START = { spentMs: 0, running: false };

const running = spentMs => ({ spentMs, running: true });
const finished = spentMs => ({ spentMs, running: false });

function deadlineWith({ deadlineMs = 6000, coldStartBoundMs = 12000 } = {}) {
  return new DaemonDeadline({ startedAtMs: STARTED_AT_MS, deadlineMs, coldStartBoundMs });
}

describe('a daemon deadline', () => {
  test('is extended by the cold starts spent, together, up to the bound', () => {
    const deadline = deadlineWith();

    assert.equal(deadline.extensionMs([]), 0);
    assert.equal(deadline.extensionMs([running(2100)]), 2100);
    assert.equal(deadline.extensionMs([finished(2100), running(400)]), 2500);
    assert.equal(deadline.extensionMs([finished(7000), finished(7000)]), 12000);
  });

  test('keeps the extension of an answered cold start through a warm command', () => {
    const deadline = deadlineWith({ coldStartBoundMs: 32000 });

    assert.equal(deadline.extensionMs([finished(26000), NO_COLD_START]), 26000);
  });

  test('is never extended without a bound', () => {
    assert.equal(deadlineWith({ coldStartBoundMs: 0 }).extensionMs([finished(2100), running(400)]), 0);
  });

  test('is not brought forward by a wall clock set back during a cold start', () => {
    const deadline = deadlineWith();

    for (const coldStart of [running(-8000), finished(-8000)]) {
      assert.equal(deadline.extensionMs([coldStart]), 0);
      assert.equal(deadline.timeLeftMs([coldStart], STARTED_AT_MS), 6000);
      assert.equal(deadline.extensionMs([finished(2100), coldStart]), 2100);
    }
  });

  test('leaves the time until its extended end', () => {
    const deadline = deadlineWith();

    assert.equal(deadline.timeLeftMs([], STARTED_AT_MS), 6000);
    assert.equal(deadline.timeLeftMs([], STARTED_AT_MS + 7000), -1000);
    assert.equal(deadline.timeLeftMs([running(2100)], STARTED_AT_MS + 7000), 1100);
  });

  test('is outlasted only by a cold start still running once the bound is spent', () => {
    const deadline = deadlineWith();

    assert.equal(deadline.outlastedItsBound([running(11999)]), false);
    assert.equal(deadline.outlastedItsBound([running(12000)]), true);
    assert.equal(deadline.outlastedItsBound([finished(11000), running(1000)]), true);
    assert.equal(deadline.outlastedItsBound([finished(13000)]), false);
    assert.equal(deadlineWith({ coldStartBoundMs: 0 }).outlastedItsBound([running(13000)]), false);
  });

  test('without a bound is next checked when it passes, whatever cold start is running', () => {
    const deadline = deadlineWith({ coldStartBoundMs: 0 });

    assert.equal(deadline.nextCheckInMs([], STARTED_AT_MS), 6000);
    assert.equal(deadline.nextCheckInMs([running(1500)], STARTED_AT_MS + 2000), 4000);
  });

  test('with no cold start running is next checked when it passes or a cold start could spend the bound', () => {
    assert.equal(deadlineWith().nextCheckInMs([], STARTED_AT_MS), 6000);
    assert.equal(deadlineWith({ coldStartBoundMs: 3000 }).nextCheckInMs([], STARTED_AT_MS), 3000);
    assert.equal(deadlineWith({ coldStartBoundMs: 3000 }).nextCheckInMs([finished(1000)], STARTED_AT_MS), 2000);
  });

  test('is checked often while a cold start runs, and sooner still as it passes or the bound is spent', () => {
    const deadline = deadlineWith();

    assert.equal(COLD_START_CHECK_INTERVAL_MS, 250);
    assert.equal(deadline.nextCheckInMs([running(1500)], STARTED_AT_MS + 2000), 250);
    assert.equal(deadline.nextCheckInMs([running(11900)], STARTED_AT_MS + 12100), 100);
    assert.equal(deadline.nextCheckInMs([finished(1000), running(0)], STARTED_AT_MS + 6900), 100);
  });

  test('is next checked when it passes once finished cold starts have spent the bound', () => {
    assert.equal(deadlineWith().nextCheckInMs([finished(13000)], STARTED_AT_MS + 14000), 4000);
  });

  test('is never checked again in less than a millisecond', () => {
    assert.equal(deadlineWith().nextCheckInMs([], STARTED_AT_MS + 6000), 1);
    assert.equal(deadlineWith().nextCheckInMs([], STARTED_AT_MS + 5999.5), 1);
  });

  test('describes its extension only when it has a bound', () => {
    assert.equal(deadlineWith({ coldStartBoundMs: 0 }).describe([running(2100)]), 'daemon deadline of 6000ms');
    assert.equal(
      deadlineWith().describe([running(2100)]),
      'daemon deadline of 6000ms, extended by 2100ms of cold start (bound 12000ms)'
    );
  });
});
