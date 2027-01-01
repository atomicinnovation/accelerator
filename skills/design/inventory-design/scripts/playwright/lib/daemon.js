// Playwright browser-context daemon server.
// Launched via: node run.js daemon --state-dir <dir>
//
// Listens on 127.0.0.1:0 (OS-assigned port). Writes server-info.json and
// server.pid atomically once ready. Handles a single sequential JSON
// request per TCP connection. Shuts down on SIGTERM, SIGINT, idle timeout,
// or per-op wall-clock timeout.

import { createServer } from 'node:http';
import nodeModule from 'node:module';
import { timingSafeEqual } from 'node:crypto';
import { writeServerInfo, writeServerStopped, removeServerFiles, ensureStateDir } from './state.js';
import { readIdentity } from './identity-handoff.js';
import { parseAuthHeader } from './auth-header.js';
import { LOCATION_URL_FIELD, AUTH_HEADER_FIELD } from './request-fields.js';
import { mergeMaskSelectors } from './mask.js';
import { guardScreenshotPath } from './path-guard.js';
import { makeError, protocolMismatch, PROTOCOL, REQUEST_ID_HEADER, TOKEN_HEADER } from './errors.js';
import { importPlaywright, resolvePlaywrightPkgPath } from './playwright-loader.js';
import { classifyLocation } from './access-policy.js';
import { interceptRequests } from './request-interception.js';
import { requestPhaseRecorder } from './request-phases.js';

// 10-min default balances cross-turn daemon reuse (Claude Code sessions
// typically span minutes) against bounding the lifetime of an
// auth-bearing browser context held in memory. Override via
// ACCELERATOR_PLAYWRIGHT_IDLE_MS.
const IDLE_MS = parseInt(process.env.ACCELERATOR_PLAYWRIGHT_IDLE_MS || '600000', 10);
const WALL_CLOCK_RAW = parseInt(process.env.ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS || '300000', 10);
const BUDGET_CEILING_MS = 1800000; // 30 min hard ceiling
const WALL_CLOCK_MS = Math.min(WALL_CLOCK_RAW, BUDGET_CEILING_MS);

// How long past the budget the backstop waits. It sits deliberately outside
// WALL_CLOCK_MS — and so outside the ceiling — because it guards the operations
// that ignore their own timeout entirely, `page.evaluate` above all, rather than
// the ones that honour it.
const WALL_CLOCK_GRACE_DEFAULT_MS = 2000;

const FORCED_EXIT_GRACE_DEFAULT_MS = 3000;

const LONGEST_TIMER_DELAY_MS = 2 ** 31 - 1;

const BROWSER_ACQUISITION_DEFAULT_MS = 180000;

// Past the acquisition budget, so that the budget, which answers with a typed
// error and closes the late browser, is what ends a stalled launch rather than
// Playwright's own timeout.
const LAUNCH_TIMEOUT_MARGIN_MS = 1000;

const UNSETTLED = new Promise(() => {});

const RECORDABLE_REQUEST_ID = /^[A-Za-z0-9._-]{1,64}$/;

function requestIdOf(req) {
  const presented = req.headers[REQUEST_ID_HEADER];
  return RECORDABLE_REQUEST_ID.test(presented ?? '') ? presented : null;
}

// BLOCKING_OPS membership: operations that perform browser I/O and must
// be wall-clock bounded. `links` joins the set because page.evaluate()
// can hang on a hostile page, mirroring the existing `evaluate` and
// `snapshot` entries.
const BLOCKING_OPS = new Set(['navigate', 'snapshot', 'links', 'screenshot', 'evaluate', 'click', 'type', 'wait_for']);

// Reads the per-request allowance fields the executor injects into every body,
// defaulting to deny-all so a body carrying neither is judged as an unflagged
// invocation is.
function allowancesOf(req) {
  return {
    allowInternal: req.allow_internal === true,
    allowInsecureScheme: req.allow_insecure_scheme === true,
  };
}

// Host and pathname only, so a token-bearing query or fragment on the refused
// hop never reaches the caller, consistent with why `links` strips the href. An
// unparseable URL falls back to a redacted placeholder rather than echoing it.
function hostAndPath(rawUrl) {
  try {
    const url = new URL(rawUrl);
    return `${url.host}${url.pathname}`;
  } catch {
    return '<redacted>';
  }
}

// The crawl's declared location URL, reduced to the origin the auth-header
// route compares each request against. The same WHATWG parser normalises both
// sides, so `https://h:443` and `https://h` compare equal. An absent value is
// the ordinary unauthenticated crawl and passes silently; a present-but-
// unparseable value warns (bound to the parse error, never the body) rather
// than being swallowed, since daemon stderr persists to the bootstrap log.
export function originOf(value) {
  if (!value) return null;
  try {
    return new URL(value).origin;
  } catch (error) {
    console.error(
      `auth-header location did not parse: ${error?.message ?? String(error)}`
    );
    return null;
  }
}

const POSITIVE_WHOLE_NUMBER = /^[1-9][0-9]*$/;

export function budgetFrom(raw, { defaultMs, ceilingMs, name, warn }) {
  if (raw === undefined || raw === '') return defaultMs;
  if (!POSITIVE_WHOLE_NUMBER.test(raw)) {
    warn(`inventory-design: ${name}=${raw} is not a positive integer; using ${defaultMs}ms`);
    return defaultMs;
  }
  const budgetMs = Number(raw);
  if (budgetMs > ceilingMs) {
    warn(`inventory-design: ${name}=${raw} exceeds ceiling; clamped to ${ceilingMs}ms`);
    return ceilingMs;
  }
  return budgetMs;
}

export function daemonGracesFrom(env, warn) {
  const shortenableFrom = (name, defaultMs) =>
    budgetFrom(env[name], { defaultMs, ceilingMs: defaultMs, name, warn });
  return {
    forcedExitGraceMs: shortenableFrom(
      'ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS',
      FORCED_EXIT_GRACE_DEFAULT_MS
    ),
    wallClockGraceMs: shortenableFrom(
      'ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS',
      WALL_CLOCK_GRACE_DEFAULT_MS
    ),
  };
}

export class BrowserAcquisitionTimedOut extends Error {
  constructor({ budgetMs, stage }) {
    super(`Chromium was not ready within the ${budgetMs}ms browser acquisition budget.`);
    this.name = 'BrowserAcquisitionTimedOut';
    this.budgetMs = budgetMs;
    this.stage = stage;
  }

  get envelope() {
    return makeError({
      error: 'browser-acquisition-timeout',
      message: this.message,
      category: 'browser',
      retryable: true,
      details: { browser_acquisition_ms: this.budgetMs, stage: this.stage },
    });
  }
}

function navigationRefusedEnvelope(refusal) {
  return makeError({
    error: 'navigation-refused',
    message: `Navigation to ${hostAndPath(refusal.url)} was refused: ${refusal.classification}.`,
    category: 'browser',
    retryable: false,
    details: { classification: refusal.classification },
  });
}

export async function startDaemon({ stateDir }) {
  // Before the state dir, before any browser, before the listening socket: if
  // the launcher did not complete its handoff there is nothing to publish, and
  // a daemon that ran on anyway would be unsupervised and un-recorded.
  const identity = readIdentity();

  ensureStateDir(stateDir);

  const warn = message => process.stderr.write(`${message}\n`);
  const browserAcquisitionMs = budgetFrom(
    process.env.ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS,
    {
      defaultMs: BROWSER_ACQUISITION_DEFAULT_MS,
      ceilingMs: BUDGET_CEILING_MS,
      name: 'ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS',
      warn,
    }
  );

  const { forcedExitGraceMs, wallClockGraceMs } = daemonGracesFrom(process.env, warn);

  const requestPhases = requestPhaseRecorder({ stateDir, warn });
  requestPhases.forgetPredecessor();

  let browser = null;
  let page = null;
  const pendingAcquisitions = new Set();
  let shutdownInitiated = false;
  let idleTimer = null;
  let requestsInFlight = 0;
  let lastActivity;

  // Set per request at the top of dispatch (deny-all default) and read by the
  // page-lifetime route handler; the refusal it records is cleared per request
  // too. Safe against interleaving only because the daemon processes one request
  // per connection sequentially (PROTOCOL.md) — a single-flight invariant the
  // handler depends on.
  let currentAllowances = { allowInternal: false, allowInsecureScheme: false };
  let lastRefusal = null;

  // Auth-header state, keyed to the crawl's declared location origin and reset
  // per request exactly as `currentAllowances` is, so a warm daemon reused
  // across crawls governs each by its own configuration. Read live through
  // getters by the page-lifetime auth-header route; cleared at request end so
  // the inter-command gap is fail-closed. Safe against interleaving only under
  // the same single-flight invariant `currentAllowances` depends on.
  let currentExpectedOrigin = null;
  let currentAuthHeader = null;

  // ------ Shutdown --------------------------------------------------------

  async function shutdown(reason, extra = {}) {
    if (shutdownInitiated) return;
    shutdownInitiated = true;
    const shutdownBeganAt = Date.now();
    const sinceLastActivityMs = Math.floor(performance.now() - lastActivity.atMonotonicMs);

    disarmIdleTimer();

    try {
      writeServerStopped(stateDir, reason, {
        ...extra,
        shutdown_began_at_ms: shutdownBeganAt,
        last_activity_at_ms: lastActivity.atEpochMs,
        since_last_activity_ms: sinceLastActivityMs,
        idle_ms: IDLE_MS,
        requests_in_flight: requestsInFlight,
      });
    } catch {}

    // Stop being discoverable before the browser goes away. Closing the
    // browser first leaves a window as long as Chromium takes to exit in
    // which the launcher's reuse check still passes — the pid is live and
    // server-info.json is present — so the next launcher dispatches onto a
    // dead page and the caller sees `Target page, context or browser has
    // been closed` instead of a clean respawn.
    removeServerFiles(stateDir);

    for (const attempt of pendingAcquisitions) attempt.abandon();
    try { await browser?.close(); } catch {}

    const exit = () => process.exit(reason === 'wall-clock' ? 2 : 0);
    server.close(exit);
    setTimeout(exit, forcedExitGraceMs).unref();
  }

  // ------ Idle timer ------------------------------------------------------

  // The epoch stamp is only for the stop record; durations are measured on the
  // monotonic clock, so a correction to the system clock cannot change them.
  function recordActivity() {
    lastActivity = { atEpochMs: Date.now(), atMonotonicMs: performance.now() };
  }

  function idleBudgetRemaining() {
    return IDLE_MS - (performance.now() - lastActivity.atMonotonicMs);
  }

  function armIdleTimer() {
    clearTimeout(idleTimer);
    const delay = Math.min(idleBudgetRemaining(), LONGEST_TIMER_DELAY_MS);
    idleTimer = setTimeout(stopIfIdleBudgetSpent, delay).unref();
  }

  function disarmIdleTimer() {
    clearTimeout(idleTimer);
    idleTimer = null;
  }

  function stopIfIdleBudgetSpent() {
    if (idleBudgetRemaining() > 0) armIdleTimer();
    else shutdown('idle');
  }

  // ------ Requests in flight ----------------------------------------------

  // A pipelined request's response is queued behind the one before it, and
  // never closes if the connection drops first, so the connection's close
  // ends the request too.
  function requestAccepted(req, res) {
    requestsInFlight += 1;
    disarmIdleTimer();
    const connection = req.socket;
    let ended = false;
    function endOnce() {
      if (ended) return;
      ended = true;
      res.off('close', endOnce);
      connection.off('close', endOnce);
      requestEnded();
    }
    res.once('close', endOnce);
    connection.once('close', endOnce);
  }

  function requestEnded() {
    requestsInFlight -= 1;
    recordActivity();
    if (requestsInFlight === 0) armIdleTimer();
  }

  // ------ Responding ------------------------------------------------------

  // Both the operation and its backstop can reach the same response, and only
  // one of them may answer: the backstop fires precisely when the operation is
  // still running, so a later completion must not write a second body onto a
  // finished response.
  function respond(res, status, body, phases) {
    if (res.writableEnded || res.headersSent) return false;
    res.writeHead(status, { 'Content-Type': 'application/json' });
    phases.responseSent();
    res.end(JSON.stringify(body));
    return true;
  }

  // ------ Wall-clock per-op timer ----------------------------------------

  // The backstop fires after the budget, not on it. Every bounded operation
  // passes WALL_CLOCK_MS to Playwright as its own timeout, so a backstop armed
  // for the same instant pre-empts the graceful path it exists to protect: the
  // caller gets a dead daemon where the operation was about to return a typed
  // envelope. The grace is what leaves room for that envelope.
  function armWallClock(opName, res, phases) {
    const backstop = setTimeout(async () => {
      const envelope = makeError({
        error: 'wall-clock-exceeded',
        message: `Operation exceeded the ${WALL_CLOCK_MS}ms wall-clock budget.`,
        category: 'browser',
        retryable: false,
        details: { op: opName, wall_clock_ms: WALL_CLOCK_MS },
      });
      // A complete response, not a raw write. Writing the envelope onto the
      // socket and then exiting leaves an HTTP client waiting on a chunked body
      // that never ends — so the one caller who needs to hear about this is the
      // one caller who never does.
      respond(res, 200, envelope, phases);
      await shutdown('wall-clock', { op: opName, wall_clock_ms: WALL_CLOCK_MS });
    }, WALL_CLOCK_MS + wallClockGraceMs);
    return function disarmWallClock() {
      clearTimeout(backstop);
    };
  }

  // ------ Browser / page --------------------------------------------------

  async function ensurePage({ onPageReady, phases }) {
    if (!page) {
      const attempt = acquireBrowserWithin(browserAcquisitionMs, phases);
      pendingAcquisitions.add(attempt);
      try {
        ({ browser, page } = await attempt.ready);
      } finally {
        pendingAcquisitions.delete(attempt);
      }
    }
    onPageReady?.();
  }

  function acquireBrowserWithin(budgetMs, phases) {
    let abandoned = false;
    let launched = null;
    let stage = 'launch';
    let expiryTimer;

    function abandon() {
      if (abandoned) return;
      abandoned = true;
      clearTimeout(expiryTimer);
      phases.acquisitionAbandoned();
      closeQuietly(launched);
    }

    function adopt(browserLaunched) {
      launched = browserLaunched;
      if (abandoned) closeQuietly(launched);
    }

    async function acquire() {
      const { chromium } = await importPlaywright({
        nsRoot: process.env.ACCELERATOR_PLAYWRIGHT_NS_ROOT,
      });
      if (abandoned) return UNSETTLED;
      // The path the executor resolved — the bundled headless shell, or the
      // design.browser_path hatch. Passing it is what makes playwright-core skip
      // its own browser registry, so a sealed read-only tree is never consulted.
      const executablePath = process.env.ACCELERATOR_DESIGN_BROWSER_EXECUTABLE;
      // The request interceptor sees only the page's own target. Site isolation
      // would move a cross-site frame's navigations onto a target of its own, and
      // a service worker's fetches never pass through the page at all, so both
      // are kept off for every request to stay judged.
      phases.browserLaunchBegan();
      adopt(
        await chromium.launch({
          headless: true,
          executablePath,
          args: ['--disable-site-isolation-trials'],
          timeout: budgetRemaining() + LAUNCH_TIMEOUT_MARGIN_MS,
        })
      );
      phases.browserLaunched();
      keepCompiledModulesForLaterDaemons();
      stage = 'page-setup';
      const ctx = await launched.newContext({ serviceWorkers: 'block' });
      const intercepted = await ctx.newPage();

      // A refusal is recorded only for the main frame, so a sub-frame abort
      // never masks the top-level result.
      await interceptRequests(intercepted, {
        getAllowances: () => currentAllowances,
        getExpectedOrigin: () => currentExpectedOrigin,
        getAuthHeader: () => currentAuthHeader,
        onMainFrameRefusal: refusal => {
          lastRefusal = refusal;
        },
      });
      phases.pageReady();
      return { browser: launched, page: intercepted };
    }

    async function acquireUnlessAbandoned() {
      try {
        const acquired = await acquire();
        if (!abandoned) return acquired;
      } catch (error) {
        if (!abandoned) throw error;
      }
      return UNSETTLED;
    }

    const deadline = performance.now() + budgetMs;
    function budgetRemaining() {
      return Math.max(0, Math.ceil(deadline - performance.now()));
    }

    const expiry = new Promise((_, reject) => {
      expiryTimer = setTimeout(
        () => reject(new BrowserAcquisitionTimedOut({ budgetMs, stage })),
        budgetMs
      );
    });
    phases.playwrightLoadBegan();
    // A page without its interceptor would navigate unjudged, so a failed
    // attempt closes its browser and the next command starts afresh.
    const ready = Promise.race([acquireUnlessAbandoned(), expiry]).then(
      acquired => {
        clearTimeout(expiryTimer);
        return acquired;
      },
      error => {
        abandon();
        throw error;
      }
    );
    return { ready, abandon };
  }

  // Node writes its compile cache only at a clean exit, which a SIGKILLed
  // daemon never reaches; after the launch, playwright-core's lazily loaded
  // modules are in it too.
  function keepCompiledModulesForLaterDaemons() {
    nodeModule.flushCompileCache?.();
  }

  function closeQuietly(launchedBrowser) {
    launchedBrowser?.close().catch(() => {});
  }

  // ------ Request handler -------------------------------------------------

  async function handleRequest(req, { onPageReady, phases }) {
    if (req.protocol !== PROTOCOL) return protocolMismatch(req.protocol);

    const cmd = req.command;

    // Every command is judged under its own allowances, and no prior request's
    // refusal bleeds through — so a warm daemon never judges one invocation's
    // navigation under another's allowances. The auth-header state rides every
    // command the same way and is cleared once the command completes, so a
    // same-origin subresource that loads lazily during a following
    // snapshot/links still carries the header, while a warm daemon reused
    // across crawls never inherits a prior crawl's auth.
    currentAllowances = allowancesOf(req);
    lastRefusal = null;
    currentExpectedOrigin = originOf(req[LOCATION_URL_FIELD]);
    currentAuthHeader = parseAuthHeader(req[AUTH_HEADER_FIELD]);
    if (currentAuthHeader && !currentExpectedOrigin) {
      console.error(
        'auth-header configured but no location origin resolved; header stripped'
      );
    }

    if (cmd === 'ping') {
      const nsRoot = process.env.ACCELERATOR_PLAYWRIGHT_NS_ROOT;
      // The launch path, not executablePath(): the latter reports playwright's
      // own browser registry, which the bundled tree and the design.browser_path
      // hatch both bypass, so it decides nothing here.
      const execPath = process.env.ACCELERATOR_DESIGN_BROWSER_EXECUTABLE;
      try {
        await import('node:fs').then(({ promises }) => promises.access(execPath));
      } catch {
        return makeError({ error: 'chromium-not-found', message: `Chromium binary not found at ${execPath}. Run \`accelerator cache repair\` to restore it.`, category: 'bootstrap', retryable: false, details: { execPath } });
      }
      let pv = 'unknown';
      try {
        const { readFile } = await import('node:fs/promises');
        const pkgFile = nsRoot
          ? resolvePlaywrightPkgPath(nsRoot)
          : new URL('../node_modules/playwright-core/package.json', import.meta.url).pathname;
        const raw = JSON.parse(await readFile(pkgFile, 'utf8'));
        pv = raw.version;
      } catch {}
      return { protocol: PROTOCOL, ok: true, node: process.version, playwright: pv, chromium: execPath };
    }

    if (cmd === 'daemon-status') {
      return { protocol: PROTOCOL, state: 'running', pid: process.pid };
    }

    if (cmd === 'daemon-stop') {
      setImmediate(() => shutdown('daemon-stop'));
      return { protocol: PROTOCOL, ok: true };
    }

    // A launcher that cleared the reuse check moments before shutdown began
    // can still arrive on an already-open connection. Answer with a typed,
    // retryable envelope rather than letting the closed browser surface as a
    // Playwright exception.
    if (shutdownInitiated) {
      return makeError({
        error: 'daemon-stopping',
        message: 'The daemon is shutting down. Run the command again; the launcher will spawn a new one.',
        category: 'browser',
        retryable: true,
      });
    }

    // All remaining commands require the browser
    await ensurePage({ onPageReady, phases });

    switch (cmd) {
      case 'navigate': {
        if (!req.url) return makeError({ error: 'missing-url', message: 'navigate requires a "url" field', category: 'usage', retryable: false });
        // The outcome is derived from the recorded refusal, not from whether
        // goto threw: an aborted navigation rejects goto, but a refused hop after
        // a settled load records without throwing.
        try {
          await page.goto(req.url, { waitUntil: 'domcontentloaded', timeout: WALL_CLOCK_MS });
        } catch (error) {
          if (lastRefusal) return navigationRefusedEnvelope(lastRefusal);
          throw error;
        }
        if (lastRefusal) return navigationRefusedEnvelope(lastRefusal);
        return { protocol: PROTOCOL, ok: true, url: page.url() };
      }

      case 'snapshot': {
        const snapshot = await page
          .locator(':root')
          .ariaSnapshot({ timeout: WALL_CLOCK_MS });
        return { protocol: PROTOCOL, snapshot };
      }

      case 'links': {
        const pageUrl = page.url();
        // The browser resolves each anchor and returns its host so Node can
        // classify it; only host authorities cross the boundary, never query
        // strings or fragments, so the host is stripped before the response.
        const raw = await page.evaluate(() => {
          const pageOrigin = location.origin;
          const pageProtocol = location.protocol;
          // Opaque-origin schemes per HTML spec: file:, data:, javascript:,
          // blob:. Chromium reports varying origin strings for these
          // (e.g. 'null', 'file://') depending on the build, so use the
          // scheme directly as the opaque-origin signal rather than
          // relying on origin-string equality.
          const OPAQUE = new Set(['file:', 'data:', 'javascript:', 'blob:']);
          return Array.from(document.querySelectorAll('a[href]')).map(a => {
            let pathname = null;
            let sameOriginRaw = false;
            let scheme = null;
            let host = null;
            try {
              const u = new URL(a.href);
              pathname = u.pathname;
              scheme = u.protocol.replace(':', '');
              host = u.host;
              // Same-origin check: both origins must match AND neither
              // side may be an opaque-origin scheme. Without the opaque
              // guard a `mailto:` or `javascript:void(0)` anchor on a
              // file:// page would be marked as same-origin, which is
              // wrong both semantically and as a security signal (the
              // locator's route-following rule trusts same_origin).
              sameOriginRaw = u.origin === pageOrigin
                && u.origin !== 'null'
                && !OPAQUE.has(u.protocol)
                && !OPAQUE.has(pageProtocol);
            } catch {
              // href could not be resolved against the current document
              // (e.g. malformed). Leave the derived fields null.
            }
            return {
              text: (a.textContent || '').replace(/\s+/g, ' ').trim(),
              pathname,
              sameOriginRaw,
              scheme,
              role: a.getAttribute('role'),
              host,
            };
          });
        });

        // Fold a policy refusal into same_origin: a destination the policy
        // would refuse is not a followable candidate, the same as a
        // cross-origin one. The full host stays in Node; only the existing wire
        // fields reach the caller.
        const allowances = allowancesOf(req);
        const links = raw.map(anchor => {
          const policyAllows =
            !anchor.host ||
            classifyLocation(
              { scheme: anchor.scheme, host: anchor.host },
              allowances
            ).ok;
          const { host, sameOriginRaw, ...rest } = anchor;
          return { ...rest, same_origin: sameOriginRaw && policyAllows };
        });
        return { protocol: PROTOCOL, url: pageUrl, links };
      }

      case 'screenshot': {
        const guard = guardScreenshotPath(req.path || 'screenshot.png');
        if (!guard.ok) return guard.error;
        const { mkdirSync } = await import('node:fs');
        const { dirname } = await import('node:path');
        mkdirSync(dirname(guard.path), { recursive: true });
        const masks = mergeMaskSelectors(req.mask || []);
        await page.screenshot({
          path: guard.path,
          mask: masks.map(sel => page.locator(sel)),
          fullPage: req.full_page ?? false,
        });
        return { protocol: PROTOCOL, ok: true, path: guard.path };
      }

      case 'evaluate': {
        if (req.expression === undefined) return makeError({ error: 'missing-expression', message: 'evaluate requires an "expression" field', category: 'usage', retryable: false });
        const result = await page.evaluate(req.expression);
        return { protocol: PROTOCOL, result };
      }

      case 'click': {
        if (!req.ref) return makeError({ error: 'missing-ref', message: 'click requires a "ref" field', category: 'usage', retryable: false });
        // page.click resolves before a triggered navigation settles, so the
        // recorded refusal, not the action's return, is authoritative.
        await page.click(req.ref, { timeout: WALL_CLOCK_MS });
        if (lastRefusal) return navigationRefusedEnvelope(lastRefusal);
        return { protocol: PROTOCOL, ok: true };
      }

      case 'type': {
        if (!req.ref) return makeError({ error: 'missing-ref', message: 'type requires a "ref" field', category: 'usage', retryable: false });
        if (req.text === undefined) return makeError({ error: 'missing-text', message: 'type requires a "text" field', category: 'usage', retryable: false });
        await page.fill(req.ref, req.text, { timeout: WALL_CLOCK_MS });
        if (lastRefusal) return navigationRefusedEnvelope(lastRefusal);
        return { protocol: PROTOCOL, ok: true };
      }

      case 'wait_for': {
        if (!req.text) return makeError({ error: 'missing-text', message: 'wait_for requires a "text" field', category: 'usage', retryable: false });
        const callerTimeout = req.timeout_ms ?? WALL_CLOCK_MS;
        const capped = Math.min(callerTimeout, WALL_CLOCK_MS);
        const truncated = capped < callerTimeout;
        try {
          await page.waitForSelector(`text=${req.text}`, { timeout: capped });
          if (lastRefusal) return navigationRefusedEnvelope(lastRefusal);
          const base = { protocol: PROTOCOL, ok: true };
          if (truncated) Object.assign(base, { truncated, caller_timeout_ms: callerTimeout });
          return base;
        } catch (e) {
          if (e.name === 'TimeoutError') {
            return makeError({
              error: 'wait-for-timeout',
              message: `wait_for timed out after ${capped}ms waiting for text "${req.text}"`,
              category: 'browser',
              retryable: true,
              details: { text: req.text, timeout_ms: capped, truncated, caller_timeout_ms: callerTimeout },
            });
          }
          throw e;
        }
      }

      default:
        return makeError({ error: 'unknown-command', message: `Unknown command: ${cmd}`, category: 'usage', retryable: false });
    }
  }

  // ------ Request authentication ------------------------------------------

  // A loopback TCP socket is not a uid boundary on Unix. A different local
  // user on a shared host cannot read the 0600 server-info.json holding this
  // token, but could otherwise connect to this port and drive the crawl's
  // browser session — and the pages the crawl itself visits could reach it by
  // CSRF or DNS rebinding. The token closes both.
  //
  // It does NOT defend against a same-uid process, which can simply read the
  // token file. That is stated rather than implied, so nobody mistakes this
  // for a sandbox.
  function authenticate(req) {
    // A legitimate client has no reason to send one, and a browser cannot
    // suppress it — so its presence means the request came from a page.
    if (req.headers.origin !== undefined) {
      return makeError({
        error: 'origin-rejected',
        message: 'Requests carrying an Origin header are refused: this daemon serves no browser origin.',
        category: 'usage',
        retryable: false,
      });
    }

    // Header only. A query parameter lands in logs, referrers and process
    // listings, so a valid token presented that way is still refused.
    const url = new URL(req.url || '/', 'http://127.0.0.1');
    if (url.searchParams.has(TOKEN_HEADER) || url.searchParams.has('token')) {
      return makeError({
        error: 'token-rejected',
        message: 'The request token must be sent as a header, never as a query parameter.',
        category: 'usage',
        retryable: false,
      });
    }

    if (!tokenMatches(req.headers[TOKEN_HEADER])) {
      return makeError({
        error: 'unauthenticated',
        message: 'Missing or invalid request token.',
        category: 'usage',
        retryable: false,
      });
    }
    return null;
  }

  function tokenMatches(presented) {
    if (typeof presented !== 'string') return false;
    const expected = Buffer.from(identity.token, 'utf8');
    const actual = Buffer.from(presented, 'utf8');
    // timingSafeEqual throws on a length mismatch, so the lengths are compared
    // first. That leaks only the length, which is fixed and public anyway.
    if (expected.length !== actual.length) return false;
    return timingSafeEqual(expected, actual);
  }

  // ------ HTTP server -----------------------------------------------------

  const server = createServer((req, res) => {
    // Refused before the body is read, from the very first accepted
    // connection.
    const refusal = authenticate(req);
    if (refusal) {
      res.writeHead(403, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(refusal));
      req.resume();
      return;
    }
    requestAccepted(req, res);

    const chunks = [];
    req.on('data', c => chunks.push(c));
    req.on('end', async () => {
      let parsed;
      let parseError = null;
      try {
        parsed = JSON.parse(Buffer.concat(chunks).toString('utf8'));
      } catch (error) {
        parseError = error;
      }
      const phases = requestPhases.received(parsed?.command ?? null, requestIdOf(req));
      if (parseError) {
        const err = makeError({ error: 'invalid-json', message: 'Request body is not valid JSON', category: 'protocol', retryable: false });
        respond(res, 400, err, phases);
        return;
      }

      const isBlocking = BLOCKING_OPS.has(parsed.command);
      let disarmWallClock = () => {};

      let result;
      try {
        result = await handleRequest(parsed, {
          phases,
          onPageReady: () => {
            if (isBlocking) disarmWallClock = armWallClock(parsed.command, res, phases);
          },
        });
      } catch (e) {
        result = e instanceof BrowserAcquisitionTimedOut
          ? e.envelope
          : makeError({ error: 'internal-error', message: e.message || String(e), category: 'browser', retryable: false });
      } finally {
        // Fail-closed between commands: a subresource that fires in the gap
        // before the next command re-declares auth is stripped, never riding
        // stale prior-command state.
        currentExpectedOrigin = null;
        currentAuthHeader = null;
      }

      disarmWallClock();

      respond(res, 200, result, phases);
    });
  });

  // ------ Startup ---------------------------------------------------------

  await new Promise((resolve, reject) => {
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      const url = `http://127.0.0.1:${port}/`;
      recordActivity();
      writeServerInfo(stateDir, {
        protocol: PROTOCOL,
        // The launcher's own observation, relayed rather than recomputed.
        pid: identity.pid,
        start_time: identity.start_time,
        start_time_source: identity.start_time_source,
        token: identity.token,
        host: '127.0.0.1',
        port,
        url,
        wall_clock_ms: WALL_CLOCK_MS,
        ready_at: new Date().toISOString(),
      });
      resolve();
    });
    server.once('error', reject);
  });

  armIdleTimer();

  process.on('SIGTERM', () => shutdown('sigterm'));
  process.on('SIGINT', () => shutdown('sigint'));
  if (process.channel) process.on('disconnect', () => shutdown('parent-gone'));

  if (WALL_CLOCK_RAW > BUDGET_CEILING_MS) {
    process.stderr.write(`inventory-design: ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS=${WALL_CLOCK_RAW} exceeds ceiling; clamped to ${BUDGET_CEILING_MS}ms\n`);
  }
}
