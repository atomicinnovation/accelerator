import { fork } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { mkdtempSync, readFileSync, realpathSync, rmSync } from 'node:fs';
import { request as httpRequest } from 'node:http';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';

import { REQUEST_ID_HEADER, TOKEN_HEADER } from './lib/errors.js';
import { readRequestPhases, readServerInfo, SERVER_STOPPED_FILE } from './lib/state.js';
import { coldStartOf, describeWait, phaseAwaited } from './request-phase-diagnosis.js';

const RUN_JS = resolve(import.meta.dirname, 'run.js');
const IDENTITY_FD = 4;
const START_UP_POLL_MS = 25;
const SIGKILL_GRACE_MS = 5000;

export class DaemonSupervisionFailure extends Error {
  constructor(headline, { phase = null, evidence = null } = {}) {
    super(renderFailure(headline, evidence));
    this.name = new.target.name;
    this.phase = phase;
    this.evidence = evidence;
  }
}

function renderFailure(headline, evidence) {
  if (!evidence) return headline;
  const lines = [
    `${headline}:`,
    evidence.wait,
    `server-stopped.json: ${evidence.serverStopped ?? 'none'}`,
  ];
  const stderr = evidence.stderr.trimEnd();
  if (stderr) {
    lines.push('daemon stderr:', ...stderr.split('\n').map(line => `  ${line}`));
  }
  return lines.join('\n');
}

export class DaemonDeadlinePassed extends DaemonSupervisionFailure {
  constructor(deadlineMs, diagnosis) {
    super(
      diagnosis
        ? `daemon deadline of ${deadlineMs}ms passed while waiting on ${diagnosis.phase}`
        : `daemon deadline of ${deadlineMs}ms passed: no daemon wait was pending; the test body itself overran`,
      diagnosis ?? {}
    );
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

function forkSupervisedDaemon({ stateDir, env, handOffIdentity }) {
  const child = fork(RUN_JS, ['daemon', '--state-dir', stateDir], {
    env: { ...env, ACCELERATOR_PLAYWRIGHT_IDENTITY_FD: String(IDENTITY_FD) },
    stdio: ['ignore', 'ignore', 'pipe', 'ipc', 'pipe'],
  });
  let stderr = '';
  child.stderr.on('data', chunk => {
    stderr += chunk;
  });
  const identityPipe = child.stdio[IDENTITY_FD];
  identityPipe.on('error', () => {});
  const exited = new Promise(settle => {
    child.once('exit', (code, signal) => settle({ code, signal }));
  });
  const stderrDrained = new Promise(settle => child.stderr.once('close', settle));
  handOffIdentity(identityPipe, child.pid);
  return {
    child,
    stateDir,
    pid: child.pid,
    identityPipe,
    exited,
    exitedWithItsStderr: exited.then(async exit => {
      await stderrDrained;
      return exit;
    }),
    stderr: () => stderr,
    hasExited: () => child.exitCode !== null || child.signalCode !== null,
    client: null,
    stopping: false,
  };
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
  #closedWith = null;
  #timers = new Set();
  #daemons = new Set();
  #pendingWaits = new Set();
  #tmpDirs = [];
  #stopOnAbort = () => this.#stopDaemons();

  constructor({
    token,
    startUpMs = 10000,
    tmpPrefix = 'supervised-daemon-',
    resolveRuntime = () => ({}),
    baseEnv = () => ({}),
    handOffIdentity = (pipe, pid) => pipe.end(`${pid}\n1700000000\np\n${token}\n`),
    routeTo = info => info.url,
    ...rest
  }) {
    this.#options = {
      token,
      startUpMs,
      tmpPrefix,
      resolveRuntime,
      baseEnv,
      handOffIdentity,
      routeTo,
      ...rest,
    };
  }

  run(exercise) {
    const { deadlineMs, signal } = this.#options;
    this.#after(deadlineMs, () => this.#deadlinePassed());
    signal?.addEventListener('abort', this.#stopOnAbort, { once: true });
    const supervisor = {
      startDaemon: env => this.#startDaemon(env),
      tmpDir: () => this.#tmpDir(),
    };
    Promise.resolve()
      .then(() => exercise(supervisor))
      .then(
        value => this.#settle({ value }),
        error => this.#settle({ error })
      );
    return this.#settled.promise;
  }

  #after(ms, act) {
    const timer = setTimeout(() => {
      this.#timers.delete(timer);
      act();
    }, ms);
    this.#timers.add(timer);
    return timer;
  }

  #every(ms, act) {
    const timer = setInterval(act, ms);
    this.#timers.add(timer);
    return timer;
  }

  #clear(timer) {
    clearTimeout(timer);
    clearInterval(timer);
    this.#timers.delete(timer);
  }

  #settle({ value, error }) {
    if (this.#closedWith) return;
    this.#closedWith = error ?? new DaemonSupervisionFailure('the daemon supervision has already ended');
    for (const timer of this.#timers) this.#clear(timer);
    this.#options.signal?.removeEventListener('abort', this.#stopOnAbort);
    if (error) this.#settled.reject(error);
    else this.#settled.resolve(value);
    this.#stopDaemons();
    this.#removeTmpDirsOnceDaemonsHaveGone();
  }

  #refuseIfClosed() {
    if (this.#closedWith) throw this.#closedWith;
  }

  #deadlinePassed() {
    const latestWait = [...this.#pendingWaits].at(-1);
    const failure = new DaemonDeadlinePassed(
      this.#options.deadlineMs,
      latestWait ? this.#diagnose(latestWait) : null
    );
    for (const wait of this.#pendingWaits) wait.reject(failure);
    this.#settle({ error: failure });
  }

  #withinDeadline(waiting, wait) {
    return new Promise((settle, fail) => {
      const pending = { ...wait, reject: fail };
      this.#pendingWaits.add(pending);
      waiting
        .then(settle, fail)
        .finally(() => this.#pendingWaits.delete(pending));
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
        stderr: daemon.stderr(),
      },
    };
  }

  async #tmpDir() {
    this.#refuseIfClosed();
    const dir = freshTmpDir(this.#options.tmpPrefix);
    this.#tmpDirs.push(dir);
    return dir;
  }

  async #startDaemon(env = {}) {
    this.#refuseIfClosed();
    const { resolveRuntime, baseEnv, handOffIdentity } = this.#options;
    const stateDir = await this.#tmpDir();
    const daemon = forkSupervisedDaemon({
      stateDir,
      env: { ...process.env, ...resolveRuntime(), ...baseEnv(stateDir), ...env },
      handOffIdentity,
    });
    this.#daemons.add(daemon);
    const info = await this.#withinDeadline(this.#startUp(daemon), {
      daemon,
      requestId: null,
      startedUp: false,
    });
    daemon.client = daemonClient({ url: this.#options.routeTo(info), token: this.#options.token });
    return {
      info,
      stateDir,
      pid: daemon.pid,
      send: command => this.#send(daemon, command),
      stderr: daemon.stderr,
      kill: signalName => daemon.child.kill(signalName),
    };
  }

  #startUp(daemon) {
    const startingUp = { daemon, requestId: null, startedUp: false };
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
          this.#stop(daemon);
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
      daemon.client.post(command, requestId).catch(transportError => {
        throw new DaemonConnectionLost(transportError, this.#diagnose(awaiting));
      }),
      awaiting
    );
    const coldStart = coldStartOf(readRequestPhases(daemon.stateDir), requestId);
    if (coldStart) this.#options.onColdStart?.(coldStart);
    return answer;
  }

  #stopDaemons() {
    for (const daemon of this.#daemons) this.#stop(daemon);
  }

  #stop(daemon) {
    if (daemon.stopping) return;
    daemon.stopping = true;
    daemon.client?.destroyOpenRequests();
    daemon.identityPipe.destroy();
    if (daemon.hasExited()) return;
    daemon.child.kill('SIGTERM');
    const sigkill = setTimeout(() => daemon.child.kill('SIGKILL'), SIGKILL_GRACE_MS);
    daemon.exited.then(() => clearTimeout(sigkill));
  }

  #removeTmpDirsOnceDaemonsHaveGone() {
    const exits = [...this.#daemons].map(daemon => daemon.exited);
    Promise.all(exits).then(() => {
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
