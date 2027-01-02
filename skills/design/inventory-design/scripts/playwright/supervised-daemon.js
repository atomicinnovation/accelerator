import { fork } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { mkdtempSync, readFileSync, realpathSync, rmSync } from 'node:fs';
import { request as httpRequest } from 'node:http';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
import { inspect } from 'node:util';

import {
  describeBrowserProcesses,
  descendantsOf,
  mainBrowserProcessOf,
  readBrowserProcessesOf,
  readProcessAncestry,
} from './browser-processes.js';
import { describeMachineUptime, readBrowserWaitOf } from './browser-wait.js';
import { DaemonDeadline } from './daemon-deadline.js';
import { REQUEST_ID_HEADER, TOKEN_HEADER } from './lib/errors.js';
import { readRequestPhases, readServerInfo, SERVER_STOPPED_FILE } from './lib/state.js';
import { coldStartOf, coldStartSpentBy, describeWait, PHASES, phaseAwaited } from './request-phase-diagnosis.js';

const RUN_JS = resolve(import.meta.dirname, 'run.js');
const IDENTITY_FD = 4;
const START_UP_POLL_MS = 25;
const SIGKILL_GRACE_MS = 5000;
const BROWSER_LAUNCH_LOG_TO_STDERR = { DEBUG: 'pw:browser', DEBUG_FILE: undefined };
const PRINTED_STDERR_END_CHARS = 8000;
const BROWSER_PROCESSES_READING_MS = 500;
const BROWSER_WAIT_READING_MS = 5000;
const REAL_CLOCK = {
  setTimeout,
  clearTimeout,
  setInterval,
  clearInterval,
  monotonicNow: () => performance.now(),
};

function sigkillGraceWithinItsDefault(requestedMs) {
  if (!Number.isInteger(requestedMs) || requestedMs <= 0) {
    throw new TypeError(
      `a SIGKILL grace must be a positive whole number of milliseconds, got ${inspect(requestedMs)} (${typeof requestedMs})`
    );
  }
  return Math.min(requestedMs, SIGKILL_GRACE_MS);
}

export class DaemonSupervisionFailure extends Error {
  constructor(headline, { phase = null, evidence = null } = {}) {
    super(renderFailure(headline, evidence));
    this.name = new.target.name;
    this.phase = phase;
    this.evidence = evidence;
  }
}

function withoutItsMiddle(stderr) {
  const leftOut = stderr.length - 2 * PRINTED_STDERR_END_CHARS;
  if (leftOut <= 0) return stderr;
  return [
    stderr.slice(0, PRINTED_STDERR_END_CHARS),
    `[${leftOut} characters left out]`,
    stderr.slice(-PRINTED_STDERR_END_CHARS),
  ].join('\n');
}

function renderFailure(headline, evidence) {
  if (!evidence) return headline;
  const lines = [
    `${headline}:`,
    evidence.wait,
    `${SERVER_STOPPED_FILE}: ${evidence.serverStopped ?? 'none'}`,
    ...(evidence.browser ?? []),
  ];
  const stderr = withoutItsMiddle(evidence.stderr.trimEnd());
  if (stderr) {
    lines.push('daemon stderr:', ...stderr.split('\n').map(line => `  ${line}`));
  }
  return lines.join('\n');
}

export class DaemonDeadlinePassed extends DaemonSupervisionFailure {
  constructor(overrun, diagnosis) {
    super(
      diagnosis
        ? `${overrun} while waiting on ${diagnosis.phase}`
        : `${overrun}: no daemon wait was pending; the test body itself overran`,
      diagnosis ?? {}
    );
  }
}

export class ColdStartOutlastedItsBound extends DaemonDeadlinePassed {
  constructor(coldStartBoundMs, diagnosis) {
    super(`cold start outlasted its bound of ${coldStartBoundMs}ms`, diagnosis);
  }
}

export class DaemonStartUpFailed extends DaemonSupervisionFailure {
  constructor(cause, diagnosis) {
    super(`daemon start-up failed: ${cause}`, diagnosis);
  }
}

export class DaemonConnectionLost extends DaemonSupervisionFailure {
  constructor(transportError, diagnosis) {
    super(
      `connection to the daemon was lost while waiting on ${diagnosis.phase} (${transportError.message})`,
      diagnosis
    );
  }
}

function describeExit({ code, signal }) {
  return signal ? `exited on ${signal}` : `exited with code ${code}`;
}

function readServerStopped(stateDir) {
  try {
    return readFileSync(resolve(stateDir, SERVER_STOPPED_FILE), 'utf8').trim();
  } catch {
    return null;
  }
}

function freshTmpDir(prefix) {
  return realpathSync(mkdtempSync(resolve(tmpdir(), prefix)));
}

function processAncestryOrNone() {
  try {
    return readProcessAncestry();
  } catch {
    return [];
  }
}

function killOutright(target) {
  try {
    process.kill(target, 'SIGKILL');
  } catch {}
}

class ForkedDaemon {
  #child;
  #identityPipe;
  #stderr = '';
  #client = null;
  #stopping = false;
  #clock;
  #sigkillGraceMs;

  constructor({ stateDir, node, env, handOffIdentity, clock, sigkillGraceMs }) {
    this.stateDir = stateDir;
    this.#clock = clock;
    this.#sigkillGraceMs = sigkillGraceMs;
    this.#child = fork(RUN_JS, ['daemon', '--state-dir', stateDir], {
      detached: true,
      execPath: node,
      execArgv: [],
      env: { ...env, ACCELERATOR_PLAYWRIGHT_IDENTITY_FD: String(IDENTITY_FD) },
      stdio: ['ignore', 'ignore', 'pipe', 'ipc', 'pipe'],
    });
    this.pid = this.#child.pid;
    this.node = this.#child.spawnfile;
    this.#child.stderr.on('data', chunk => {
      this.#stderr += chunk;
    });
    this.#identityPipe = this.#child.stdio[IDENTITY_FD];
    this.#identityPipe.on('error', () => {});
    this.exited = new Promise(settle => {
      this.#child.once('exit', (code, signal) => settle({ code, signal }));
    });
    const stderrDrained = new Promise(settle => this.#child.stderr.once('close', settle));
    this.exitedWithItsStderr = this.exited.then(async exit => {
      await stderrDrained;
      return exit;
    });
    handOffIdentity(this.#identityPipe, this.pid);
  }

  stderr = () => this.#stderr;

  connectTo(url, token) {
    this.#client = daemonClient({ url, token });
  }

  post(command, requestId) {
    return this.#client.post(command, requestId);
  }

  signal(signalName) {
    this.#child.kill(signalName);
  }

  #hasExited() {
    return this.#child.exitCode !== null || this.#child.signalCode !== null;
  }

  stop() {
    if (this.#stopping) return;
    this.#stopping = true;
    this.#client?.destroyOpenRequests();
    this.#identityPipe.destroy();
    if (this.#hasExited()) return;
    this.#child.kill('SIGTERM');
    const sigkill = this.#clock.setTimeout(() => this.#killWithItsBrowser(), this.#sigkillGraceMs);
    this.exited.then(() => this.#clock.clearTimeout(sigkill));
  }

  #killWithItsBrowser() {
    const descendants = descendantsOf(this.pid, processAncestryOrNone());
    this.#child.kill('SIGKILL');
    for (const { pid, pgid } of descendants) {
      killOutright(pgid === pid ? -pid : pid);
    }
  }
}

function daemonClient({ url, token }) {
  const openRequests = new Set();
  const { hostname, port } = new URL(url);

  function post(command, requestId) {
    return new Promise((settle, fail) => {
      const body = JSON.stringify(command);
      const req = httpRequest(
        {
          hostname,
          port,
          path: '/',
          method: 'POST',
          agent: false,
          headers: {
            'content-type': 'application/json',
            'content-length': Buffer.byteLength(body),
            [TOKEN_HEADER]: token,
            [REQUEST_ID_HEADER]: requestId,
          },
        },
        res => {
          const chunks = [];
          res.on('data', chunk => chunks.push(chunk));
          res.on('error', fail);
          res.on('end', () => {
            try {
              settle(JSON.parse(Buffer.concat(chunks).toString('utf8')));
            } catch (error) {
              fail(error);
            }
          });
        }
      );
      openRequests.add(req);
      req.on('error', fail);
      req.on('close', () => {
        openRequests.delete(req);
        fail(new Error('the connection closed before the answer arrived'));
      });
      req.end(body);
    });
  }

  function destroyOpenRequests() {
    for (const req of openRequests) req.destroy();
  }

  return { post, destroyOpenRequests };
}

class DaemonSupervision {
  #options;
  #settled = Promise.withResolvers();
  #closure = null;
  #timers = new Set();
  #daemons = new Set();
  #pendingWaits = new Set();
  #deadline = null;
  #answeredColdStarts = [];
  #tmpDirs = [];
  #stopOnAbort = () => this.#stopDaemons();

  constructor({
    token,
    deadlineMs,
    coldStartBoundMs = 0,
    signal = null,
    onColdStart = () => {},
    startUpMs = 10000,
    tmpPrefix = 'supervised-daemon-',
    resolveNode,
    resolveRuntime = () => ({}),
    baseEnv = () => ({}),
    handOffIdentity = (pipe, pid) => pipe.end(`${pid}\n1700000000\np\n${token}\n`),
    routeTo = info => info.url,
    readBrowserProcesses = readBrowserProcessesOf,
    readBrowserWait = readBrowserWaitOf,
    sigkillGraceMs = SIGKILL_GRACE_MS,
    clock = REAL_CLOCK,
  }) {
    this.#options = {
      token,
      deadlineMs,
      coldStartBoundMs,
      signal,
      onColdStart,
      startUpMs,
      tmpPrefix,
      resolveNode,
      resolveRuntime,
      baseEnv,
      handOffIdentity,
      routeTo,
      readBrowserProcesses,
      readBrowserWait,
      sigkillGraceMs: sigkillGraceWithinItsDefault(sigkillGraceMs),
      clock,
    };
  }

  run(exercise) {
    const { deadlineMs, coldStartBoundMs, signal } = this.#options;
    const startedAtMs = this.#options.clock.monotonicNow();
    this.#deadline = new DaemonDeadline({ startedAtMs, deadlineMs, coldStartBoundMs });
    this.#checkDeadlineAgain([], startedAtMs);
    signal?.addEventListener('abort', this.#stopOnAbort, { once: true });
    const supervisor = {
      startDaemon: env => this.#startDaemon(env),
      tmpDir: () => this.#tmpDir(),
    };
    Promise.resolve()
      .then(() => exercise(supervisor))
      .then(
        value => this.#settle({ failed: false, value }),
        error => this.#settle({ failed: true, error })
      );
    return this.#settled.promise;
  }

  #after(ms, act) {
    const timer = this.#options.clock.setTimeout(() => {
      this.#timers.delete(timer);
      act();
    }, ms);
    this.#timers.add(timer);
    return timer;
  }

  #every(ms, act) {
    const timer = this.#options.clock.setInterval(act, ms);
    this.#timers.add(timer);
    return timer;
  }

  #clear(timer) {
    this.#options.clock.clearTimeout(timer);
    this.#options.clock.clearInterval(timer);
    this.#timers.delete(timer);
  }

  #settle(outcome) {
    if (this.#closure) return;
    this.#closure = outcome;
    for (const timer of this.#timers) this.#clear(timer);
    this.#options.signal?.removeEventListener('abort', this.#stopOnAbort);
    if (outcome.failed) this.#settled.reject(outcome.error);
    else this.#settled.resolve(outcome.value);
    this.#stopDaemons();
    this.#removeTmpDirsOnceNothingReadsThem();
  }

  #refuseIfClosed() {
    if (!this.#closure) return;
    if (this.#closure.failed) throw this.#closure.error;
    throw new DaemonSupervisionFailure('the daemon supervision has already ended');
  }

  #checkDeadlineAgain(coldStarts, now) {
    this.#after(this.#deadline.nextCheckInMs(coldStarts, now), () => this.#checkDeadline());
  }

  #checkDeadline() {
    const now = this.#options.clock.monotonicNow();
    const coldStarts = [...this.#answeredColdStarts, ...this.#pendingColdStarts()];
    if (this.#deadline.outlastedItsBound(coldStarts)) this.#coldStartOutlastedItsBound(coldStarts);
    else if (this.#deadline.timeLeftMs(coldStarts, now) <= 0) this.#deadlinePassed(coldStarts);
    else this.#checkDeadlineAgain(coldStarts, now);
  }

  #pendingColdStarts() {
    return [...this.#pendingWaits].flatMap(pendingWait => {
      const record = readRequestPhases(pendingWait.daemon.stateDir);
      const spent = coldStartSpentBy(record, pendingWait.requestId, Date.now());
      return spent ? [{ ...spent, pendingWait }] : [];
    });
  }

  #coldStartOutlastedItsBound(coldStarts) {
    const { pendingWait } = coldStarts.find(coldStart => coldStart.running);
    this.#overrun(new ColdStartOutlastedItsBound(this.#options.coldStartBoundMs, this.#diagnose(pendingWait)));
  }

  #deadlinePassed(coldStarts) {
    const latestWait = [...this.#pendingWaits].at(-1);
    this.#overrun(
      new DaemonDeadlinePassed(
        `${this.#deadline.describe(coldStarts)} passed`,
        latestWait ? this.#diagnose(latestWait) : null
      )
    );
  }

  #overrun(failure) {
    for (const pendingWait of this.#pendingWaits) pendingWait.reject(failure);
    this.#settle({ failed: true, error: failure });
  }

  #withinDeadline(outcome, awaited) {
    return new Promise((settle, fail) => {
      const pendingWait = { ...awaited, outcome, reject: fail };
      this.#pendingWaits.add(pendingWait);
      outcome
        .then(settle, fail)
        .finally(() => this.#pendingWaits.delete(pendingWait));
    });
  }

  #diagnose({ daemon, requestId, startedUp }) {
    const record = readRequestPhases(daemon.stateDir);
    const phase = phaseAwaited({ startedUp, record, requestId });
    return {
      phase,
      evidence: {
        wait: describeWait({ phase, record, requestId, pid: daemon.pid, now: Date.now() }),
        serverStopped: readServerStopped(daemon.stateDir),
        browser: phase === PHASES.COLD_START && this.#failureIsSeen() ? this.#describeBrowserOf(daemon) : null,
        stderr: daemon.stderr(),
      },
    };
  }

  #failureIsSeen() {
    return !this.#closure && !this.#options.signal?.aborted;
  }

  #describeBrowserOf(daemon) {
    return [...this.#describeBrowserProcessesOf(daemon), describeMachineUptime()];
  }

  #describeBrowserProcessesOf(daemon) {
    try {
      const processes = this.#options.readBrowserProcesses(daemon.pid, { limitMs: BROWSER_PROCESSES_READING_MS });
      return [
        ...describeBrowserProcesses(processes),
        ...this.#describeWaitOf(mainBrowserProcessOf(daemon.pid, processes)),
      ];
    } catch (error) {
      return [`browser processes: could not be read (${error.message})`];
    }
  }

  #describeWaitOf(browser) {
    if (!browser) return [];
    try {
      return this.#options.readBrowserWait(browser.pid, { limitMs: BROWSER_WAIT_READING_MS });
    } catch (error) {
      return [`browser wait: could not be read (${error.message})`];
    }
  }

  async #tmpDir() {
    return this.#claimTmpDir();
  }

  #claimTmpDir() {
    this.#refuseIfClosed();
    const dir = freshTmpDir(this.#options.tmpPrefix);
    this.#tmpDirs.push(dir);
    return dir;
  }

  async #startDaemon(env = {}) {
    const { resolveNode, resolveRuntime, baseEnv, handOffIdentity, clock, sigkillGraceMs } = this.#options;
    const stateDir = this.#claimTmpDir();
    const daemon = new ForkedDaemon({
      stateDir,
      node: resolveNode(),
      env: {
        ...process.env,
        NODE_OPTIONS: undefined,
        ...BROWSER_LAUNCH_LOG_TO_STDERR,
        ...resolveRuntime(),
        ...baseEnv(stateDir),
        ...env,
      },
      handOffIdentity,
      clock,
      sigkillGraceMs,
    });
    this.#daemons.add(daemon);
    const startingUp = { daemon, requestId: null, startedUp: false };
    const info = await this.#withinDeadline(this.#startUp(startingUp), startingUp);
    daemon.connectTo(this.#options.routeTo(info), this.#options.token);
    return {
      info,
      stateDir,
      pid: daemon.pid,
      node: daemon.node,
      send: command => this.#send(daemon, command),
      stderr: daemon.stderr,
      kill: signalName => daemon.signal(signalName),
    };
  }

  #startUp(startingUp) {
    const { daemon } = startingUp;
    return new Promise((settle, fail) => {
      let finished = false;
      const finish = outcome => {
        if (finished) return;
        finished = true;
        this.#clear(poll);
        this.#clear(budget);
        outcome();
      };
      const published = () => readServerInfo(daemon.stateDir);
      const poll = this.#every(START_UP_POLL_MS, () => {
        const info = published();
        if (info?.url) finish(() => settle(info));
      });
      const budget = this.#after(this.#options.startUpMs, () =>
        finish(() => {
          fail(
            new DaemonStartUpFailed(
              `the daemon did not start within ${this.#options.startUpMs}ms`,
              this.#diagnose(startingUp)
            )
          );
          daemon.stop();
        })
      );
      daemon.exitedWithItsStderr.then(exit =>
        finish(() => {
          const info = published();
          if (info?.url) settle(info);
          else fail(new DaemonStartUpFailed(`the daemon ${describeExit(exit)}`, this.#diagnose(startingUp)));
        })
      );
    });
  }

  async #send(daemon, command) {
    this.#refuseIfClosed();
    const requestId = randomUUID();
    const awaiting = { daemon, requestId, startedUp: true };
    const answer = await this.#withinDeadline(
      daemon.post(command, requestId).catch(transportError => {
        throw new DaemonConnectionLost(transportError, this.#diagnose(awaiting));
      }),
      awaiting
    );
    const record = readRequestPhases(daemon.stateDir);
    const spent = coldStartSpentBy(record, requestId, Date.now());
    if (spent) this.#answeredColdStarts.push({ ...spent, running: false });
    const coldStart = coldStartOf(record, requestId);
    if (coldStart) this.#options.onColdStart(coldStart);
    return answer;
  }

  #stopDaemons() {
    for (const daemon of this.#daemons) daemon.stop();
  }

  #removeTmpDirsOnceNothingReadsThem() {
    const exits = [...this.#daemons].map(daemon => daemon.exited);
    const outcomes = [...this.#pendingWaits].map(pendingWait => pendingWait.outcome);
    Promise.allSettled([...exits, ...outcomes]).then(() => {
      for (const dir of this.#tmpDirs) {
        try {
          rmSync(dir, { recursive: true, force: true });
        } catch {}
      }
    });
  }
}

export function superviseDaemons(options, exercise) {
  return new DaemonSupervision(options).run(exercise);
}
