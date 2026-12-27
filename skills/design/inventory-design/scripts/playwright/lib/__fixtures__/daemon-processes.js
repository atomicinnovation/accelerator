import { existsSync, readFileSync } from 'node:fs';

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

function pidsIn(listing) {
  return listing.trim().split('\n').filter(Boolean).map(Number);
}

export function daemonsThatLoadedTheFake(pidLog) {
  return existsSync(pidLog) ? pidsIn(readFileSync(pidLog, 'utf8')) : [];
}
