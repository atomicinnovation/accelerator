import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { homedir, uptime } from 'node:os';
import { resolve } from 'node:path';

const SAMPLE = '/usr/bin/sample';
const SAMPLE_SECONDS = 1;
const SAMPLE_OUTPUT_LIMIT_BYTES = 64 * 1024 * 1024;
const SHOWN_THREAD_LINES = 60;
const SHOWN_ENDS_LINES = 15;
const SHOWN_LINE_CHARS = 160;

const THREADS_HEADING = 'Call graph:\n';
const ENDS_HEADING = 'Sort by top of stack';
const ADDRESS = / {2}\[0x[0-9a-f,.x]+\]$/;

function withoutTheHomeFolder(text) {
  const home = homedir();
  return home.length > 1 ? text.replaceAll(home, '~') : text;
}

function runSample(sample, pid, limitMs) {
  const { error, status, stdout, stderr } = spawnSync(sample, [String(pid), String(SAMPLE_SECONDS), '-file', '/dev/stdout'], {
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'pipe'],
    timeout: limitMs,
    killSignal: 'SIGKILL',
    maxBuffer: SAMPLE_OUTPUT_LIMIT_BYTES,
  });
  if (error?.code === 'ETIMEDOUT') throw new Error(`sample gave no answer within ${limitMs}ms`);
  if (error) throw new Error(`sample could not be started (${error.code})`);
  if (status !== 0) {
    const reason = stderr.trim().split('\n').at(-1);
    throw new Error(shortened(reason) || `sample ended with status ${status}`);
  }
  return stdout;
}

function shortened(line) {
  return withoutTheHomeFolder(line).slice(0, SHOWN_LINE_CHARS);
}

function firstLinesOf(section, limit) {
  const lines = section.trimEnd().split('\n');
  const shown = lines.slice(0, limit).map(line => shortened(`  ${line.replace(/^ {4}/, '').replace(ADDRESS, '')}`));
  const leftOut = lines.length - shown.length;
  return leftOut > 0 ? [...shown, `  [${leftOut} lines left out]`] : shown;
}

function sampledWaitOf(pid, { sample, limitMs }) {
  const output = runSample(sample, pid, limitMs);
  const sections = output.split(/\n\s*\n/);
  const threads = sections.find(section => section.startsWith(THREADS_HEADING));
  if (!threads) throw new Error('sample showed no call graph');
  const ends = sections.find(section => section.startsWith(ENDS_HEADING));
  return [
    `browser ${pid} sampled for ${SAMPLE_SECONDS} s, each thread down to what it waits in:`,
    ...firstLinesOf(threads.slice(THREADS_HEADING.length), SHOWN_THREAD_LINES),
    ...(ends ? firstLinesOf(ends, SHOWN_ENDS_LINES) : []),
  ];
}

function readIfAllowed(path) {
  try {
    return readFileSync(path, 'utf8').trim();
  } catch {
    return '';
  }
}

function kernelWaitOf(pid, procDir) {
  const wait = readIfAllowed(resolve(procDir, String(pid), 'wchan'));
  if (!wait || wait === '0') return [];
  const stack = readIfAllowed(resolve(procDir, String(pid), 'stack'));
  return [`browser ${pid} waits in ${wait}`, ...(stack ? firstLinesOf(stack, SHOWN_THREAD_LINES) : [])];
}

export function readBrowserWaitOf(pid, { platform = process.platform, sample = SAMPLE, procDir = '/proc', limitMs }) {
  if (platform === 'darwin') return sampledWaitOf(pid, { sample, limitMs });
  if (platform === 'linux') return kernelWaitOf(pid, procDir);
  return [];
}

export function describeMachineUptime(readUptime = uptime) {
  try {
    return `machine uptime: ${Math.floor(readUptime())} s`;
  } catch (error) {
    return `machine uptime: could not be read (${error.message})`;
  }
}
