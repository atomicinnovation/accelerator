import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';

import { CONTENTION_ALLOWANCE_MS } from './test-timing.js';

export function isAlive(pid) {
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
}

export function killSurvivors(pids) {
  for (const pid of pids) {
    if (isAlive(pid)) process.kill(pid, 'SIGKILL');
  }
}

export function holdTheEventLoopUntilEnded(pid) {
  const deadline = Date.now() + CONTENTION_ALLOWANCE_MS;
  while (Date.now() < deadline) {
    const { stdout } = spawnSync('ps', ['-o', 'state=', '-p', String(pid)], { encoding: 'utf8' });
    if (/^(Z|$)/.test(stdout.trim())) return;
  }
  assert.fail(`process ${pid} did not end within ${CONTENTION_ALLOWANCE_MS}ms`);
}

function pidsIn(listing) {
  return listing.trim().split('\n').filter(Boolean).map(Number);
}

export function daemonsThatLoadedTheFake(pidLog) {
  return existsSync(pidLog) ? pidsIn(readFileSync(pidLog, 'utf8')) : [];
}
