import assert from 'node:assert/strict';

import { daemonTestsAgainst, DIAGNOSIS_ALLOWANCE_MS } from '../../../daemon-test-declaration.js';
import { DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS } from '../test-timing.js';
import { AGAINST_THE_FAKE_BROWSER, startedDaemon } from './against-the-fake-browser.js';

const GRACE_FOR_DAEMONS_THAT_NEVER_REACH_THEIR_FORCED_EXIT_MS = 1000;

const daemonTest = daemonTestsAgainst({
  ...AGAINST_THE_FAKE_BROWSER,
  sigkillGraceMs: GRACE_FOR_DAEMONS_THAT_NEVER_REACH_THEIR_FORCED_EXIT_MS,
});

const HUNG_COMMAND_TIMEOUT_MS = DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + DIAGNOSIS_ALLOWANCE_MS;

daemonTest('a command that never settles', { timeout: HUNG_COMMAND_TIMEOUT_MS }, async daemons => {
  const daemon = await startedDaemon(daemons);
  await daemon.send({ protocol: 1, command: 'evaluate', expression: 'new Promise(() => {})' });
});

daemonTest('a cold command', { timeout: 10000 }, async daemons => {
  const daemon = await startedDaemon(daemons, { FAKE_PLAYWRIGHT_LAUNCH_MS: '200' });
  const answer = await daemon.send({ protocol: 1, command: 'navigate', url: 'about:blank' });
  assert.equal(answer.ok, true, JSON.stringify(answer));
});

daemonTest('a daemon whose browser never finishes closing', { timeout: 10000 }, async daemons => {
  const daemon = await startedDaemon(daemons, { FAKE_PLAYWRIGHT_CLOSE_NEVER_SETTLES: '1' });
  await daemon.send({ protocol: 1, command: 'evaluate', expression: '0' });
});
