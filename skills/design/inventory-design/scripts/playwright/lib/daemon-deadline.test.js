import { describe, test } from 'node:test';
import assert from 'node:assert/strict';

import { COLD_START_CHECK_INTERVAL_MS, coldStartSpentBy, DaemonDeadline } from '../daemon-deadline.js';

const REQUEST_ID = 'request-1';
const STARTED_AT_MS = 1000;
const NO_COLD_START = { spentMs: 0, running: false };

const running = spentMs => ({ spentMs, running: true });
const finished = spentMs => ({ spentMs, running: false });

function recordOf(stamps) {
  return { request_id: REQUEST_ID, command: 'evaluate', received_at_ms: 4900, ...stamps };
}

function deadlineWith({ deadlineMs = 6000, coldStartBoundMs = 12000 } = {}) {
  return new DaemonDeadline({ startedAtMs: STARTED_AT_MS, deadlineMs, coldStartBoundMs });
}

describe('the cold start a request has spent, for the daemon deadline', () => {
  test('a request with no cold start of its own on record has spent none', () => {
    const another = { ...recordOf({ playwright_load_began_at_ms: 5000 }), request_id: 'request-2' };

    for (const record of [null, another, recordOf({}), recordOf({ response_sent_at_ms: 5100 })]) {
      assert.deepEqual(coldStartSpentBy(record, REQUEST_ID, 9000), NO_COLD_START, JSON.stringify(record));
    }
  });

  test('a cold start whose page is not yet ready is running, and has spent the time since its load began', () => {
    const loading = recordOf({ playwright_load_began_at_ms: 5000 });
    const launched = recordOf({
      playwright_load_began_at_ms: 5000,
      browser_launch_began_at_ms: 5500,
      browser_launched_at_ms: 8000,
    });

    assert.deepEqual(coldStartSpentBy(loading, REQUEST_ID, 9000), running(4000));
    assert.deepEqual(coldStartSpentBy(launched, REQUEST_ID, 9000), running(4000));
  });

  test('a cold start whose page is ready has finished, whatever its request does next', () => {
    const inItsCommand = recordOf({ playwright_load_began_at_ms: 5000, page_ready_at_ms: 7500 });
    const answered = { ...inItsCommand, response_sent_at_ms: 8800 };

    assert.deepEqual(coldStartSpentBy(inItsCommand, REQUEST_ID, 9000), finished(2500));
    assert.deepEqual(coldStartSpentBy(answered, REQUEST_ID, 9000), finished(2500));
  });

  test('a cold start abandoned before its page was ready ended when its request was answered', () => {
    const abandoned = recordOf({ playwright_load_began_at_ms: 5000, response_sent_at_ms: 5600 });

    assert.deepEqual(coldStartSpentBy(abandoned, REQUEST_ID, 9000), finished(600));
  });
});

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
