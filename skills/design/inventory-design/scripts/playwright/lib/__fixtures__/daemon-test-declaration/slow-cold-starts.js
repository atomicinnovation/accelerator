import assert from 'node:assert/strict';

import { daemonTestsAgainst, DIAGNOSIS_ALLOWANCE_MS } from '../../../daemon-test-declaration.js';
import { LAUNCH_THAT_NEVER_RETURNS } from '../supervised-daemons.js';
import { DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS } from '../test-timing.js';
import { AGAINST_THE_FAKE_BROWSER, startedDaemon } from './against-the-fake-browser.js';

const daemonTest = daemonTestsAgainst(AGAINST_THE_FAKE_BROWSER);
const daemonTestWithAShortBound = daemonTestsAgainst({ ...AGAINST_THE_FAKE_BROWSER, coldStartBoundMs: 3000 });

const SLOW_LAUNCH_MS = DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + 1000;

daemonTest('a cold start slower than its deadline', { timeout: DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + DIAGNOSIS_ALLOWANCE_MS }, async daemons => {
  const daemon = await startedDaemon(daemons, { FAKE_PLAYWRIGHT_LAUNCH_MS: String(SLOW_LAUNCH_MS) });
  const answer = await daemon.send({ protocol: 1, command: 'navigate', url: 'about:blank' });
  assert.equal(answer.ok, true, JSON.stringify(answer));
});

daemonTestWithAShortBound('a cold start that never finishes', { timeout: 10000 }, async daemons => {
  const daemon = await startedDaemon(daemons, LAUNCH_THAT_NEVER_RETURNS);
  await daemon.send({ protocol: 1, command: 'navigate', url: 'about:blank' });
});

function blockFor(ms) {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
}

const daemonTestWithASlowDiagnosis = daemonTestsAgainst({
  ...AGAINST_THE_FAKE_BROWSER,
  coldStartBoundMs: 3000,
  readBrowserProcesses: () => {
    blockFor(8000);
    return [];
  },
});

daemonTestWithASlowDiagnosis('a cold start diagnosed past the timeout', { timeout: 7000 }, async daemons => {
  const daemon = await startedDaemon(daemons, LAUNCH_THAT_NEVER_RETURNS);
  await daemon.send({ protocol: 1, command: 'navigate', url: 'about:blank' });
});
