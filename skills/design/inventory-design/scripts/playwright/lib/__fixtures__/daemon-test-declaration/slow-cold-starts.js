import assert from 'node:assert/strict';

import { daemonTestsAgainst } from '../../../daemon-test-declaration.js';
import { LAUNCH_THAT_NEVER_RETURNS } from '../supervised-daemons.js';
import { AGAINST_THE_FAKE_BROWSER, startedDaemon } from './against-the-fake-browser.js';

const daemonTest = daemonTestsAgainst(AGAINST_THE_FAKE_BROWSER);
const daemonTestWithAShortBound = daemonTestsAgainst({ ...AGAINST_THE_FAKE_BROWSER, coldStartBoundMs: 3000 });

daemonTest('a cold start slower than its deadline', { timeout: 4000 }, async daemons => {
  const daemon = await startedDaemon(daemons, { FAKE_PLAYWRIGHT_LAUNCH_MS: '6000' });
  const answer = await daemon.send({ protocol: 1, command: 'navigate', url: 'about:blank' });
  assert.equal(answer.ok, true, JSON.stringify(answer));
});

daemonTestWithAShortBound('a cold start that never finishes', { timeout: 10000 }, async daemons => {
  const daemon = await startedDaemon(daemons, LAUNCH_THAT_NEVER_RETURNS);
  await daemon.send({ protocol: 1, command: 'navigate', url: 'about:blank' });
});
