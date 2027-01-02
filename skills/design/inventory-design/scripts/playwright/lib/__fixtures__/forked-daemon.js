// The real daemon is forked against a fake browser that evaluates expressions
// in Node, so a command takes exactly as long as the test asks and Chromium's
// speed never enters the timings.

import { fork } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, realpathSync, rmSync } from 'node:fs';
import { request } from 'node:http';
import { connect } from 'node:net';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { readRequestPhases, readServerInfo, SERVER_STOPPED_FILE } from '../state.js';
import {
  BROWSER_THAT_EVALUATES_IN_NODE,
  CONTENTION_ALLOWANCE_MS,
  eventually,
} from './test-timing.js';
import { START_UP_LIMIT_MS } from './supervised-daemons.js';

export const BUDGET_THAT_NEVER_RUNS_OUT = 120000;
export const WALL_CLOCK_GRACE_MS = 2000;
export const WALL_CLOCK_SPARING_A_CONTENDED_COMMAND_MS = CONTENTION_ALLOWANCE_MS - WALL_CLOCK_GRACE_MS;

const HANDOFF_FD = 4;
const TEST_TOKEN = 'lifetimetokenlifetimetokenlifet0';

export function evaluation(ms) {
  return {
    protocol: 1,
    command: 'evaluate',
    expression: `new Promise(resolve => setTimeout(() => resolve('done'), ${Number(ms)}))`,
  };
}

export const WARM_UP = { protocol: 1, command: 'evaluate', expression: '0' };

export const STATUS = { protocol: 1, command: 'daemon-status' };

export const EVALUATION_THAT_NEVER_SETTLES = {
  protocol: 1,
  command: 'evaluate',
  expression: 'new Promise(() => {})',
};

function post(url, body, { onRequest, token = TEST_TOKEN, requestId } = {}) {
  return new Promise((settle, fail) => {
    const { hostname, port } = new URL(url);
    const req = request(
      {
        hostname,
        port,
        path: '/',
        method: 'POST',
        headers: {
          'content-type': 'application/json',
          'content-length': Buffer.byteLength(body),
          'x-accelerator-token': token,
          ...(requestId === undefined ? {} : { 'x-accelerator-request-id': requestId }),
        },
      },
      res => {
        const chunks = [];
        res.on('data', chunk => chunks.push(chunk));
        res.on('end', () => {
          try {
            settle({
              status: res.statusCode,
              body: JSON.parse(Buffer.concat(chunks).toString('utf8')),
            });
          } catch (error) {
            fail(error);
          }
        });
      }
    );
    req.on('error', fail);
    req.end(body);
    onRequest?.(req);
  });
}

function rawRequest(command) {
  const body = JSON.stringify(command);
  return [
    'POST / HTTP/1.1',
    'host: 127.0.0.1',
    'content-type: application/json',
    `content-length: ${Buffer.byteLength(body)}`,
    `x-accelerator-token: ${TEST_TOKEN}`,
    '',
    body,
  ].join('\r\n');
}

function pipelined(url, commands) {
  const { hostname, port } = new URL(url);
  return new Promise((settle, fail) => {
    const socket = connect({ host: hostname, port: Number(port) }, () => {
      socket.write(commands.map(rawRequest).join(''));
      settle(socket);
    });
    socket.on('error', fail);
  });
}

function browserEvents(log, event) {
  if (!existsSync(log)) return 0;
  return readFileSync(log, 'utf8').split('\n').filter(line => line === event).length;
}

function handOffTestIdentity(pipe, pid) {
  pipe.end(`${pid}\n1700000000\np\n${TEST_TOKEN}\n`);
}

function forkedDaemon({ stateDir, idleMs, extraEnv, handOffIdentity }) {
  const child = fork(
    resolve(import.meta.dirname, '../../run.js'),
    ['daemon', '--state-dir', stateDir],
    {
      detached: true,
      env: {
        ...process.env,
        ACCELERATOR_PLAYWRIGHT_IDENTITY_FD: String(HANDOFF_FD),
        ACCELERATOR_PLAYWRIGHT_NS_ROOT: BROWSER_THAT_EVALUATES_IN_NODE,
        ACCELERATOR_PLAYWRIGHT_IDLE_MS: String(idleMs),
        FAKE_PLAYWRIGHT_LOG: resolve(stateDir, 'playwright.log'),
        ...extraEnv,
      },
      stdio: ['ignore', 'ignore', 'pipe', 'ipc', 'pipe'],
    }
  );
  handOffIdentity(child.stdio[HANDOFF_FD], child.pid);
  return child;
}

export async function withDaemon(
  {
    idleMs,
    env = {},
    prepareSlot = () => {},
    handOffIdentity = handOffTestIdentity,
    startUpLimitMs = START_UP_LIMIT_MS,
  },
  exercise
) {
  const stateDir = realpathSync(mkdtempSync(resolve(tmpdir(), 'forked-daemon-')));
  prepareSlot(stateDir);
  const forkedAt = Date.now();
  const child = forkedDaemon({ stateDir, idleMs, extraEnv: env, handOffIdentity });
  const exited = new Promise(settle => child.once('exit', settle));
  let ending = null;
  child.once('close', (code, signal) => {
    ending = signal ? `on ${signal}` : `with code ${code}`;
  });
  let stderr = '';
  child.stderr.on('data', chunk => {
    stderr += chunk;
  });
  function publishedInfo() {
    const published = readServerInfo(stateDir);
    if (!published && ending) throw new Error(`the daemon exited ${ending} before it had started:\n${stderr}`);
    return published;
  }
  let info = null;
  try {
    info = await eventually(
      publishedInfo,
      startUpLimitMs,
      'server-info.json did not appear'
    );
    const readyAt = Date.now();
    const log = resolve(stateDir, 'playwright.log');
    await exercise({
      forkedAt,
      readyAt,
      stateDir,
      requestPhases: () => readRequestPhases(stateDir),
      signal: name => child.kill(name),
      exited: ms =>
        Promise.race([
          exited,
          sleep(ms, undefined, { ref: false }).then(() => {
            throw new Error(`the daemon did not exit within ${ms}ms`);
          }),
        ]),
      stderr: () => stderr,
      send: async command => (await post(info.url, JSON.stringify(command))).body,
      sendWithRequestId: async (command, requestId) =>
        (await post(info.url, JSON.stringify(command), { requestId })).body,
      sendText: text => post(info.url, text),
      sendUnauthenticated: command =>
        post(info.url, JSON.stringify(command), { token: 'not-the-token' }),
      pipeline: commands => pipelined(info.url, commands),
      abandon: command =>
        new Promise(settle => {
          post(info.url, JSON.stringify(command), { onRequest: settle }).catch(() => {});
        }),
      browserEvents: event => browserEvents(log, event),
      browserEventsSeen: (event, count, { dueWithinMs = 0 } = {}) =>
        eventually(
          () => browserEvents(log, event) >= count,
          dueWithinMs + CONTENTION_ALLOWANCE_MS,
          `${count} ${event} event(s) were not seen`
        ),
      evaluationsStarted: count =>
        eventually(
          () => browserEvents(log, 'evaluate') >= count,
          CONTENTION_ALLOWANCE_MS,
          `${count} evaluation(s) did not start`
        ),
      stopRecord: ms =>
        eventually(
          () => {
            const path = resolve(stateDir, SERVER_STOPPED_FILE);
            return existsSync(path) && JSON.parse(readFileSync(path, 'utf8'));
          },
          ms,
          'server-stopped.json did not appear'
        ),
    });
  } finally {
    child.kill(info ? 'SIGTERM' : 'SIGKILL');
    await exited;
    rmSync(stateDir, { recursive: true, force: true });
  }
}
