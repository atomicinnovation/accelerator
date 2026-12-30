import assert from 'node:assert/strict';
import { appendFileSync } from 'node:fs';

import { daemonTestsAgainst, DIAGNOSIS_ALLOWANCE_MS } from '../../../daemon-test-declaration.js';
import { BROWSER_THAT_EVALUATES_IN_NODE, DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS } from '../test-timing.js';

const daemonTest = daemonTestsAgainst({
  token: 'declarationtokendeclarationtoke0',
  tmpPrefix: 'daemon-test-declaration-',
  resolveRuntime: () => ({ ACCELERATOR_PLAYWRIGHT_NS_ROOT: BROWSER_THAT_EVALUATES_IN_NODE }),
  baseEnv: () => ({ ACCELERATOR_PLAYWRIGHT_IDLE_MS: '20000' }),
});

async function startedDaemon(daemons, env) {
  const daemon = await daemons.startDaemon(env);
  appendFileSync(process.env.DECLARATION_PID_LOG, `${daemon.pid}\n`);
  return daemon;
}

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
