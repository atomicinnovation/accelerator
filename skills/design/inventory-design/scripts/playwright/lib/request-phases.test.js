import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, realpathSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
import { requestPhaseRecorder } from './request-phases.js';
import { readRequestPhases, writeRequestPhases } from './state.js';
import { occupyRecordWithDirectory } from './__fixtures__/unwritable-record.js';

function withSlot(exercise) {
  const stateDir = realpathSync(mkdtempSync(resolve(tmpdir(), 'request-phases-test-')));
  try { exercise(stateDir); }
  finally { rmSync(stateDir, { recursive: true, force: true }); }
}

function clockFrom(...instants) {
  const remaining = [...instants];
  return () => remaining.shift();
}

function warnings() {
  const seen = [];
  return { seen, warn: message => seen.push(message) };
}

test('a received request is recorded with its id, command and arrival', () => {
  withSlot(stateDir => {
    const recorder = requestPhaseRecorder({ stateDir, now: clockFrom(100) });

    recorder.received('navigate', 'r-1');

    assert.deepEqual(readRequestPhases(stateDir), {
      protocol: 1, request_id: 'r-1', command: 'navigate', received_at_ms: 100,
    });
  });
});

test("a cold request's stamps accumulate in order on its record", () => {
  withSlot(stateDir => {
    const recorder = requestPhaseRecorder({ stateDir, now: clockFrom(100, 105, 110, 150, 170, 190) });

    const request = recorder.received('navigate', 'r-1');
    request.playwrightLoadBegan();
    request.browserLaunchBegan();
    request.browserLaunched();
    request.pageReady();
    request.responseSent();

    assert.deepEqual(readRequestPhases(stateDir), {
      protocol: 1,
      request_id: 'r-1',
      command: 'navigate',
      received_at_ms: 100,
      playwright_load_began_at_ms: 105,
      browser_launch_began_at_ms: 110,
      browser_launched_at_ms: 150,
      page_ready_at_ms: 170,
      response_sent_at_ms: 190,
    });
  });
});

test("a new request's record carries nothing forward from the one before", () => {
  withSlot(stateDir => {
    const recorder = requestPhaseRecorder({ stateDir, now: clockFrom(100, 110, 150, 170, 190, 300, 320) });
    const cold = recorder.received('navigate', 'r-1');
    cold.browserLaunchBegan();
    cold.browserLaunched();
    cold.pageReady();
    cold.responseSent();

    const warm = recorder.received('snapshot', null);
    warm.responseSent();

    assert.deepEqual(readRequestPhases(stateDir), {
      protocol: 1,
      request_id: null,
      command: 'snapshot',
      received_at_ms: 300,
      response_sent_at_ms: 320,
    });
  });
});

test('a request superseded by a newer one stamps nothing further', () => {
  withSlot(stateDir => {
    const recorder = requestPhaseRecorder({ stateDir, now: clockFrom(100, 200, 300) });
    const superseded = recorder.received('evaluate', 'r-1');
    recorder.received('ping', 'r-2');

    superseded.responseSent();

    assert.deepEqual(readRequestPhases(stateDir), {
      protocol: 1, request_id: 'r-2', command: 'ping', received_at_ms: 200,
    });
  });
});

test("an abandoned request's browser acquisition stamps nothing further, and its answer is still recorded", () => {
  withSlot(stateDir => {
    const recorder = requestPhaseRecorder({ stateDir, now: clockFrom(100, 105, 110, 300) });
    const request = recorder.received('navigate', 'r-1');
    request.playwrightLoadBegan();
    request.browserLaunchBegan();

    request.acquisitionAbandoned();
    request.browserLaunched();
    request.pageReady();
    request.responseSent();

    assert.deepEqual(readRequestPhases(stateDir), {
      protocol: 1,
      request_id: 'r-1',
      command: 'navigate',
      received_at_ms: 100,
      playwright_load_began_at_ms: 105,
      browser_launch_began_at_ms: 110,
      response_sent_at_ms: 300,
    });
  });
});

test('a record that cannot be written fails nothing and warns once', () => {
  withSlot(stateDir => {
    occupyRecordWithDirectory(stateDir);
    const { seen, warn } = warnings();
    const recorder = requestPhaseRecorder({ stateDir, now: Date.now, warn });

    const first = recorder.received('navigate', 'r-1');
    first.playwrightLoadBegan();
    first.browserLaunchBegan();
    first.browserLaunched();
    first.pageReady();
    first.responseSent();
    recorder.received('ping', 'r-2').responseSent();

    assert.equal(seen.length, 1, JSON.stringify(seen));
    assert.match(seen[0], /request-phases\.json/);
  });
});

test("forgetting a predecessor's record removes it", () => {
  withSlot(stateDir => {
    writeRequestPhases(stateDir, { request_id: 'stale', command: 'navigate', received_at_ms: 1 });
    const recorder = requestPhaseRecorder({ stateDir });

    recorder.forgetPredecessor();

    assert.equal(readRequestPhases(stateDir), null);
  });
});

test("a predecessor's record that cannot be removed fails nothing and shares the one warning", () => {
  withSlot(stateDir => {
    occupyRecordWithDirectory(stateDir);
    const { seen, warn } = warnings();
    const recorder = requestPhaseRecorder({ stateDir, now: Date.now, warn });

    recorder.forgetPredecessor();
    recorder.received('ping', 'r-1').responseSent();

    assert.equal(seen.length, 1, JSON.stringify(seen));
    assert.match(seen[0], /request-phases\.json/);
  });
});
