import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';

import {
  coldStartOf,
  coldStartSpentBy,
  describeColdStart,
  describeWait,
  phaseAwaited,
  PHASES,
} from '../request-phase-diagnosis.js';
import { requestPhaseRecorder } from './request-phases.js';
import { readRequestPhases } from './state.js';

const AWAITED = 'req-1';

function recordOf(fields) {
  return { protocol: 1, request_id: AWAITED, command: 'navigate', received_at_ms: 1000, ...fields };
}

const LOADING = { playwright_load_began_at_ms: 1005 };
const LAUNCHING = { ...LOADING, browser_launch_began_at_ms: 1010 };
const LAUNCHED = { ...LAUNCHING, browser_launched_at_ms: 1310 };
const PAGE_READY = { ...LAUNCHED, page_ready_at_ms: 1350 };
const ANSWERED = { ...PAGE_READY, response_sent_at_ms: 1400 };

describe('the phase a waiting client is waiting on', () => {
  test('a daemon that has not started up is awaited in start-up', () => {
    assert.equal(
      phaseAwaited({ startedUp: false, record: null, requestId: AWAITED }),
      PHASES.START_UP
    );
  });

  test('an answered request is awaited in its reply', () => {
    assert.equal(
      phaseAwaited({ startedUp: true, record: recordOf(ANSWERED), requestId: AWAITED }),
      PHASES.REPLY
    );
  });

  test('a request whose browser acquisition began and whose page is not ready is awaited in its cold start', () => {
    for (const fields of [LOADING, LAUNCHING, LAUNCHED]) {
      assert.equal(
        phaseAwaited({ startedUp: true, record: recordOf(fields), requestId: AWAITED }),
        PHASES.COLD_START
      );
    }
  });

  test('a request received and not answered on a ready browser is awaited in its command', () => {
    for (const fields of [{}, PAGE_READY]) {
      assert.equal(
        phaseAwaited({ startedUp: true, record: recordOf(fields), requestId: AWAITED }),
        PHASES.COMMAND
      );
    }
  });

  test('a request with no record is awaited unrecorded', () => {
    assert.equal(
      phaseAwaited({ startedUp: true, record: null, requestId: AWAITED }),
      PHASES.UNRECORDED
    );
  });

  test("another request's record, however far it got, leaves the awaited request unrecorded", () => {
    for (const fields of [LAUNCHING, ANSWERED]) {
      const stale = { ...recordOf(fields), request_id: 'req-0' };
      assert.equal(
        phaseAwaited({ startedUp: true, record: stale, requestId: AWAITED }),
        PHASES.UNRECORDED
      );
    }
  });

  test('a started daemon whose record shows a launch began is in cold start whatever else the slot holds', () => {
    assert.equal(
      phaseAwaited({ startedUp: true, record: recordOf(LAUNCHING), requestId: AWAITED }),
      PHASES.COLD_START
    );
  });

  test('a record written by the daemon\'s own recorder is classified by the same field names', () => {
    const stateDir = mkdtempSync(resolve(tmpdir(), 'request-phase-diagnosis-'));
    try {
      const request = requestPhaseRecorder({ stateDir }).received('navigate', AWAITED);
      request.playwrightLoadBegan();

      assert.equal(
        phaseAwaited({ startedUp: true, record: readRequestPhases(stateDir), requestId: AWAITED }),
        PHASES.COLD_START
      );

      request.browserLaunchBegan();
      request.browserLaunched();
      request.pageReady();
      request.responseSent();
      const record = readRequestPhases(stateDir);

      assert.equal(phaseAwaited({ startedUp: true, record, requestId: AWAITED }), PHASES.REPLY);
      assert.notEqual(coldStartOf(record, AWAITED), null);
    } finally {
      rmSync(stateDir, { recursive: true, force: true });
    }
  });
});

describe('the cold start a request has spent', () => {
  test('a request with no cold start of its own on record has spent none', () => {
    const another = { ...recordOf(LOADING), request_id: 'req-0' };

    for (const record of [null, another, recordOf({}), recordOf({ response_sent_at_ms: 1100 })]) {
      assert.deepEqual(coldStartSpentBy(record, AWAITED, 5000), null, JSON.stringify(record));
    }
  });

  test('a cold start whose page is not yet ready is running, and has lasted since its load began', () => {
    for (const stamps of [LOADING, LAUNCHING, LAUNCHED]) {
      assert.deepEqual(coldStartSpentBy(recordOf(stamps), AWAITED, 5000), { beganAtMs: 1005, endedAtMs: 5000, running: true });
    }
  });

  test('a cold start whose page is ready has finished, whatever its request does next', () => {
    for (const stamps of [PAGE_READY, ANSWERED]) {
      assert.deepEqual(coldStartSpentBy(recordOf(stamps), AWAITED, 5000), { beganAtMs: 1005, endedAtMs: 1350, running: false });
    }
  });

  test('a cold start abandoned before its page was ready ended when its request was answered', () => {
    const abandoned = recordOf({ ...LOADING, response_sent_at_ms: 1605 });

    assert.deepEqual(coldStartSpentBy(abandoned, AWAITED, 5000), { beganAtMs: 1005, endedAtMs: 1605, running: false });
  });
});

describe('the cold start a request paid', () => {
  test('a request that acquired the browser reports its playwright-core load, launch and page setup', () => {
    assert.deepEqual(coldStartOf(recordOf(ANSWERED), AWAITED), {
      totalMs: 345,
      loadMs: 5,
      launchMs: 300,
      pageSetupMs: 40,
    });
  });

  test('a request that did not complete acquiring the browser reports none', () => {
    for (const fields of [{}, LOADING, LAUNCHING, LAUNCHED]) {
      assert.equal(coldStartOf(recordOf(fields), AWAITED), null);
    }
  });

  test("another request's cold start is not the awaited request's", () => {
    assert.equal(coldStartOf({ ...recordOf(ANSWERED), request_id: 'req-0' }, AWAITED), null);
  });

  test('no record reports none', () => {
    assert.equal(coldStartOf(null, AWAITED), null);
  });

  test('a cold start is described with its playwright-core load, launch and page setup', () => {
    assert.equal(
      describeColdStart({ totalMs: 345, loadMs: 5, launchMs: 300, pageSetupMs: 40 }),
      'cold start 345ms (playwright-core load 5ms, launch 300ms, page setup 40ms)'
    );
  });
});

describe('what a waiting client is waiting for, in words', () => {
  const now = 2000;

  test('start-up names the daemon that has not published itself', () => {
    assert.equal(
      describeWait({ phase: PHASES.START_UP, record: null, requestId: null, pid: 42, now }),
      'daemon 42 has not written server-info.json'
    );
  });

  test('a cold start still loading playwright-core names how long ago the load began', () => {
    assert.equal(
      describeWait({ phase: PHASES.COLD_START, record: recordOf(LOADING), requestId: AWAITED, now }),
      'request req-1 (navigate) began loading playwright-core 995ms ago and has not finished'
    );
  });

  test('a cold start still launching names how long ago the launch began', () => {
    assert.equal(
      describeWait({ phase: PHASES.COLD_START, record: recordOf(LAUNCHING), requestId: AWAITED, now }),
      'request req-1 (navigate) began launching Chromium 990ms ago and has not finished'
    );
  });

  test('a cold start setting up its page names how long ago Chromium launched', () => {
    assert.equal(
      describeWait({ phase: PHASES.COLD_START, record: recordOf(LAUNCHED), requestId: AWAITED, now }),
      'request req-1 (navigate) launched Chromium 690ms ago and its page is not yet set up'
    );
  });

  test('a command received names how long ago it was received', () => {
    assert.equal(
      describeWait({ phase: PHASES.COMMAND, record: recordOf(PAGE_READY), requestId: AWAITED, now }),
      'request req-1 (navigate) was received 1000ms ago and has not been answered'
    );
  });

  test('an unrecorded request says the daemon has no record of it', () => {
    assert.equal(
      describeWait({ phase: PHASES.UNRECORDED, record: null, requestId: AWAITED, now }),
      'request req-1 has no record in request-phases.json'
    );
  });

  test('a reply names how long ago the daemon answered', () => {
    assert.equal(
      describeWait({ phase: PHASES.REPLY, record: recordOf(ANSWERED), requestId: AWAITED, now }),
      'request req-1 (navigate) was answered 600ms ago and the answer has not arrived'
    );
  });
});
