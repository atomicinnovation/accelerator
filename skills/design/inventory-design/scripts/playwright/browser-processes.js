import { execFileSync } from 'node:child_process';

const ANCESTRY_COLUMNS = 'pid=,ppid=,pgid=';
const COLUMNS = `${ANCESTRY_COLUMNS},state=,time=,etime=,ucomm=`;
const UNINTERRUPTIBLE = 'in an uninterruptible wait, often for a disk';
const STATES = {
  R: 'running or ready to run',
  S: 'asleep',
  I: 'asleep',
  D: UNINTERRUPTIBLE,
  U: UNINTERRUPTIBLE,
  T: 'stopped',
  Z: 'ended',
};

function linesOf(ps, args, limitMs) {
  try {
    return execFileSync(ps, args, {
      encoding: 'utf8',
      stdio: ['ignore', 'pipe', 'ignore'],
      timeout: limitMs,
      killSignal: 'SIGKILL',
    })
      .trim()
      .split('\n');
  } catch (error) {
    if (error.code !== 'ETIMEDOUT') throw error;
    throw new Error(`ps gave no answer within ${limitMs}ms`, { cause: error });
  }
}

function processOn(line) {
  const [pid, ppid, pgid, state, cpuTime, elapsed, ...name] = line.trim().split(/\s+/);
  return { pid: Number(pid), ppid: Number(ppid), pgid: Number(pgid), state, cpuTime, elapsed, name: name.join(' ') };
}

export function readProcessAncestry({ limitMs } = {}) {
  return linesOf('ps', ['-A', '-o', ANCESTRY_COLUMNS], limitMs).map(line => {
    const [pid, ppid, pgid] = line.trim().split(/\s+/).map(Number);
    return { pid, ppid, pgid };
  });
}

function readProcessTable({ ps, limitMs }) {
  return linesOf(ps, ['-A', '-o', COLUMNS], limitMs).map(processOn);
}

export function descendantsOf(ancestor, table) {
  const descendants = [];
  let generation = [ancestor];
  while (generation.length > 0) {
    const children = table.filter(entry => generation.includes(entry.ppid));
    descendants.push(...children);
    generation = children.map(child => child.pid);
  }
  return descendants;
}

function isRunning(pid, table) {
  return table.some(entry => entry.pid === pid && !entry.state.startsWith('Z'));
}

function chromiumTypesOf(pids, ps, limitMs) {
  try {
    const lines = linesOf(ps, ['-ww', '-o', 'pid=,args=', '-p', pids.join(',')], limitMs);
    return new Map(lines.map(line => [parseInt(line, 10), / --type=([a-z-]+)/.exec(line)?.[1] ?? '-']));
  } catch {
    return new Map();
  }
}

export function readBrowserProcessesOf(daemonPid, { ps = 'ps', limitMs }) {
  const startedAt = performance.now();
  const table = readProcessTable({ ps, limitMs });
  if (!isRunning(daemonPid, table)) throw new Error('the daemon has gone');
  const processes = descendantsOf(daemonPid, table);
  if (processes.length === 0) return [];
  const leftMs = Math.max(1, Math.floor(limitMs - (performance.now() - startedAt)));
  const types = chromiumTypesOf(processes.map(({ pid }) => pid), ps, leftMs);
  return processes.map(entry => ({ ...entry, type: types.get(entry.pid) ?? 'type unknown' }));
}

export function mainBrowserProcessOf(daemonPid, processes) {
  return processes.find(({ ppid, state }) => ppid === daemonPid && !state.startsWith('Z'));
}

export function describeBrowserProcesses(processes) {
  if (processes.length === 0) return ['browser processes: none'];
  return [
    'browser processes (pid, state, CPU time, elapsed time, name, Chromium type):',
    ...processes.map(
      ({ pid, state, cpuTime, elapsed, name, type }) =>
        `  ${pid}  ${state} (${STATES[state[0]] ?? 'another state'})  CPU ${cpuTime}  elapsed ${elapsed}  ${name}  ${type}`
    ),
  ];
}
