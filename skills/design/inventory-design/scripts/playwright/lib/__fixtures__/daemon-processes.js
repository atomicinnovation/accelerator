import { execFileSync } from 'node:child_process';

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

export function daemonsStartedBy(parentPid) {
  try {
    return execFileSync('pgrep', ['-P', String(parentPid), '-f', 'run.js daemon'], { encoding: 'utf8' })
      .trim()
      .split('\n')
      .filter(Boolean)
      .map(Number);
  } catch {
    return [];
  }
}
