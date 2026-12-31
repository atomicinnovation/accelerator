import { appendFileSync } from 'node:fs';

import { BROWSER_THAT_EVALUATES_IN_NODE } from '../test-timing.js';

export const AGAINST_THE_FAKE_BROWSER = {
  token: 'declarationtokendeclarationtoke0',
  tmpPrefix: 'daemon-test-declaration-',
  resolveNode: () => process.execPath,
  resolveRuntime: () => ({ ACCELERATOR_PLAYWRIGHT_NS_ROOT: BROWSER_THAT_EVALUATES_IN_NODE }),
  baseEnv: () => ({ ACCELERATOR_PLAYWRIGHT_IDLE_MS: '20000' }),
};

export async function startedDaemon(daemons, env) {
  const daemon = await daemons.startDaemon(env);
  appendFileSync(process.env.DECLARATION_PID_LOG, `${daemon.pid}\n`);
  return daemon;
}
