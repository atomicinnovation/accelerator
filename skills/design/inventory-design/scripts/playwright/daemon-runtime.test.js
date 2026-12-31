// Daemon tests that need a real Playwright runtime.
//
// They live at the playwright/ root, outside the `lib/*.test.js` glob the unit
// lane discovers, because `node --test` has no way to run only some of a file's
// cases per lane. A runtime-dependent assertion therefore has to live in a file
// the unit lane never reaches, not merely be labelled opt-in inside one it does.
//
// Nothing here skips. The runtime lane's own preflight guarantees a runtime
// before any of this runs, so an absent one is a visible failure rather than a
// silent pass — the pattern this suite exists to stop reproducing.

import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { resolve } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';

import { descendantsOf, readProcessAncestry } from './browser-processes.js';
import { daemonTestsAgainst } from './daemon-test-declaration.js';
import { declaredPlaywrightVersion, requireNode, requirePinnedNodeVersion, requireRuntime } from './runtime-preflight.js';

const TEST_TOKEN = 'runtimetokenruntimetokenruntime0';

const daemonTest = daemonTestsAgainst({
  resolveNode: requireNode,
  resolveRuntime: requireRuntime,
  token: TEST_TOKEN,
  startUpMs: 10000,
  tmpPrefix: 'daemon-runtime-',
  baseEnv: () => ({ ACCELERATOR_PLAYWRIGHT_IDLE_MS: '20000' }),
});

daemonTest('ping returns ok: true without launching a browser', { timeout: 20000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  const res = await daemon.send({ protocol: 1, command: 'ping' });
  assert.equal(res.ok, true);
  assert.equal(daemon.node, requireNode());
  assert.equal(res.node, requirePinnedNodeVersion());
  assert.equal(res.playwright, declaredPlaywrightVersion());
  assert.equal(typeof res.chromium, 'string');
});

// A privacy contract over the daemon — what a crawl may hand back about a
// page's anchors. Extracting real anchors from a real page needs a real
// Chromium, so unlike the spawn properties there is no honest way to make this
// runtime-free.

const LINKS_FIXTURE = readFileSync(
  resolve(import.meta.dirname, '__fixtures__/links.html'),
  'utf8'
);

async function linksOf(daemon, url) {
  const navigated = await daemon.send({ protocol: 1, command: 'navigate', url });
  assert.equal(navigated.ok, true, JSON.stringify(navigated));
  return daemon.send({ protocol: 1, command: 'links' });
}

function linksOfFixture(daemon, headers = {}) {
  return withServer(
    (_req, res) => {
      res.writeHead(200, { 'content-type': 'text/html', ...headers });
      res.end(LINKS_FIXTURE);
    },
    url => linksOf(daemon, url)
  );
}

daemonTest('links names the current page and resolves same-origin paths', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  const res = await linksOfFixture(daemon);
  const body = JSON.stringify(res);

  assert.ok(Array.isArray(res.links), body);
  assert.ok(res.url.startsWith('http://127.0.0.1:'), body);
  assert.ok(body.includes('"pathname":"/work-items"'), body);
  assert.ok(body.includes('/library/work-items'), body);
});

daemonTest('links normalises anchor text and preserves role verbatim', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  const res = await linksOfFixture(daemon);
  const texts = res.links.map(l => l.text);
  const roles = res.links.map(l => l.role);

  assert.ok(texts.includes('Library Items'), JSON.stringify(texts));
  assert.ok(roles.includes('button'), JSON.stringify(roles));
  assert.ok(roles.includes(null), JSON.stringify(roles));
});

daemonTest('every anchor on an opaque-origin page reports same_origin false', { timeout: 30000 }, async daemons => {
  // about:blank has an opaque origin, so nothing can be same-origin with it,
  // not even another about:blank URL whose origin is the same "null". Reporting
  // otherwise would tell a crawler to follow links it should not.
  const daemon = await daemons.startDaemon();
  await daemon.send({ protocol: 1, command: 'navigate', url: 'about:blank' });
  await daemon.send({
    protocol: 1,
    command: 'evaluate',
    expression: `document.body.innerHTML = ${JSON.stringify(
      '<a href="about:blank#top">Top</a>' +
        '<a href="https://example.com/external">External</a>' +
        '<a href="mailto:user@example.com">Contact</a>'
    )}`,
  });
  const res = await daemon.send({ protocol: 1, command: 'links' });

  assert.equal(res.links.length, 3, JSON.stringify(res));
  assert.ok(
    res.links.every(l => l.same_origin === false),
    JSON.stringify(res.links)
  );
});

daemonTest('links reports each anchor scheme', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  const res = await linksOfFixture(daemon);
  const schemes = new Set(res.links.map(l => l.scheme));
  for (const scheme of ['http', 'https', 'mailto']) {
    assert.ok(schemes.has(scheme), `${scheme} missing from ${[...schemes]}`);
  }
});

daemonTest('links returns no raw href, resolved URL, query string or fragment', { timeout: 30000 }, async daemons => {
  // The contract that makes `links` safe to hand to a model: it describes where
  // an anchor points without echoing anything the page put in the URL.
  const daemon = await daemons.startDaemon();
  const res = await linksOfFixture(daemon);
  const body = JSON.stringify(res);

  for (const forbidden of [
    '"href"',
    '"resolved"',
    '"host"',
    '"sameOriginRaw"',
    'q=foo',
    '#top',
  ]) {
    assert.ok(!body.includes(forbidden), `${forbidden} leaked into ${body}`);
  }
});

daemonTest('links on about:blank returns an empty list rather than an error', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  const res = await linksOf(daemon, 'about:blank');
  assert.equal(res.url, 'about:blank');
  assert.deepEqual(res.links, []);
});

// Navigation classification over a real browser: the interceptor must fire per
// redirect hop and per page-initiated navigation, which a mocked one cannot
// prove. A link-local host stands in for the metadata endpoint; the loopback
// server that redirects to it is itself always allowed, so only the hop can
// produce a link-local refusal.

const INTERNAL_URL = 'http://169.254.169.254/';

// A cloud runner's metadata service answers at INTERNAL_URL, so a navigation
// allowed through to it can succeed. Nothing serves this port on a link-local
// address that no platform claims; the connection is refused, unreachable or
// never completes, and the last ends only when the navigation's own timeout,
// the wall-clock budget, runs out.
const UNSERVED_LINK_LOCAL_URL = 'http://169.254.0.1:65000/';

const GIVE_UP_ON_A_DEAD_HOST_QUICKLY = { ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: '5000' };

async function withServer(handler, body) {
  const server = createServer(handler);
  await new Promise(started => server.listen(0, '127.0.0.1', started));
  const url = `http://127.0.0.1:${server.address().port}/`;
  try {
    return await body(url);
  } finally {
    await new Promise(closed => server.close(closed));
  }
}

function redirectTo(target) {
  return (_req, res) => {
    res.writeHead(302, { location: target });
    res.end();
  };
}

function serveHtml(html) {
  return (_req, res) => {
    res.writeHead(200, { 'content-type': 'text/html' });
    res.end(html);
  };
}

daemonTest('a redirect to a link-local host is refused, not followed', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  await withServer(redirectTo(INTERNAL_URL), async serverUrl => {
    const res = await daemon.send({
      protocol: 1,
      command: 'navigate',
      url: serverUrl,
    });
    assert.equal(res.error, 'navigation-refused', JSON.stringify(res));
    assert.equal(res.retryable, false, JSON.stringify(res));
    assert.equal(res.details.classification, 'link-local');
    assert.ok(!res.message.includes('?'), res.message);
  });
});

daemonTest('a file:// navigation is refused, as the executor refuses the location', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  const res = await daemon.send({
    protocol: 1,
    command: 'navigate',
    url: `file://${resolve(import.meta.dirname, '__fixtures__/links.html')}`,
  });
  assert.equal(res.error, 'navigation-refused', JSON.stringify(res));
  assert.equal(res.details.classification, 'malformed');
});

daemonTest('allow_internal lets a link-local redirect past classification', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon(GIVE_UP_ON_A_DEAD_HOST_QUICKLY);
  await withServer(redirectTo(UNSERVED_LINK_LOCAL_URL), async serverUrl => {
    const res = await daemon.send({
      protocol: 1,
      command: 'navigate',
      url: serverUrl,
      allow_internal: true,
    });
    // Classification allows the hop; the fetch to a dead link-local host then
    // fails, so the outcome is a connection error, never navigation-refused.
    assert.equal(res.error, 'internal-error', JSON.stringify(res));
  });
});

daemonTest('two navigations on one daemon are judged under their own allowances', { timeout: 40000 }, async daemons => {
  const daemon = await daemons.startDaemon(GIVE_UP_ON_A_DEAD_HOST_QUICKLY);
  await withServer(redirectTo(UNSERVED_LINK_LOCAL_URL), async serverUrl => {
    const allowed = await daemon.send({
      protocol: 1,
      command: 'navigate',
      url: serverUrl,
      allow_internal: true,
    });
    assert.equal(allowed.error, 'internal-error', JSON.stringify(allowed));
    const refused = await daemon.send({
      protocol: 1,
      command: 'navigate',
      url: serverUrl,
    });
    assert.equal(refused.error, 'navigation-refused', JSON.stringify(refused));
    assert.equal(refused.details.classification, 'link-local');
  });
});

daemonTest('a sub-frame navigation to an internal host does not mask the main frame', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  const html = `<!doctype html><meta charset=utf8><iframe src="${INTERNAL_URL}"></iframe>main`;
  await withServer(serveHtml(html), async serverUrl => {
    const res = await daemon.send({
      protocol: 1,
      command: 'navigate',
      url: serverUrl,
    });
    assert.equal(res.ok, true, JSON.stringify(res));
  });
});

daemonTest('a click that navigates to an internal host is refused', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  const html = `<!doctype html><meta charset=utf8><a id="go" href="${INTERNAL_URL}">go</a>`;
  await withServer(serveHtml(html), async serverUrl => {
    await daemon.send({ protocol: 1, command: 'navigate', url: serverUrl });
    const res = await daemon.send({
      protocol: 1,
      command: 'click',
      ref: '#go',
    });
    assert.equal(res.error, 'navigation-refused', JSON.stringify(res));
    assert.equal(res.details.classification, 'link-local');
  });
});

daemonTest('a scripted redirect to an internal host after load is aborted', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  const html =
    `<!doctype html><meta charset=utf8><body>ok<script>` +
    `setTimeout(function(){location.href=${JSON.stringify(INTERNAL_URL)};},50);` +
    `</script></body>`;
  await withServer(serveHtml(html), async serverUrl => {
    const nav = await daemon.send({
      protocol: 1,
      command: 'navigate',
      url: serverUrl,
    });
    assert.equal(nav.ok, true, JSON.stringify(nav));
    await new Promise(r => setTimeout(r, 400));
    const location = await daemon.send({
      protocol: 1,
      command: 'evaluate',
      expression: 'location.href',
    });
    assert.ok(
      !String(location.result).startsWith('http://169.254'),
      JSON.stringify(location)
    );
  });
});

// The auth-header path, end to end over a real browser: the header is attached
// on the crawl's declared location origin and stripped on every other. The tests
// play the client's role, putting location_url and auth_header in the request
// body directly; the daemon reads no environment for auth.

const BEARER = 'design-crawl-bearer-value';
const AUTH_HEADER = `Authorization: Bearer ${BEARER}`;

function authFor(locationUrl) {
  return { location_url: locationUrl, auth_header: AUTH_HEADER };
}

function gated(secret) {
  return (req, res) => {
    if (req.headers.authorization === `Bearer ${BEARER}`) {
      res.writeHead(200, { 'content-type': 'text/html' });
      res.end(`<!doctype html><meta charset=utf8><body>${secret}</body>`);
    } else {
      res.writeHead(401, { 'content-type': 'text/html' });
      res.end('<!doctype html><meta charset=utf8><body>denied</body>');
    }
  };
}

function recorder(seen, html = '<!doctype html><meta charset=utf8><body>ok</body>') {
  return (req, res) => {
    seen.push({ path: req.url, authorization: req.headers.authorization });
    res.writeHead(200, { 'content-type': 'text/html' });
    res.end(html);
  };
}

// Answers the CORS preflight for a cross-origin fetch that carries Authorization,
// so the actual GET fires and a deleted header is observable as a real absence
// on the target rather than a request that never left.
function corsRecorder(seen) {
  const cors = {
    'access-control-allow-origin': '*',
    'access-control-allow-headers': 'authorization',
  };
  return (req, res) => {
    seen.push({ method: req.method, authorization: req.headers.authorization });
    if (req.method === 'OPTIONS') {
      res.writeHead(204, cors);
      res.end();
    } else {
      res.writeHead(200, { ...cors, 'content-type': 'text/plain' });
      res.end('asset');
    }
  };
}

function callsB(bUrl) {
  return serveHtml(
    `<!doctype html><meta charset=utf8><body>A<script>` +
      `window.fetchB=function(){return fetch(${JSON.stringify(bUrl)},` +
      `{headers:{Authorization:'Bearer ${BEARER}'}}).then(function(r){return r.status;});};` +
      `</script></body>`
  );
}

function firesLate(seen, latePath) {
  return recorder(
    seen,
    `<!doctype html><meta charset=utf8><body>ready<script>` +
      `window.fireLate=function(){return fetch(${JSON.stringify(latePath)})` +
      `.then(function(r){return r.status;});};` +
      `</script></body>`
  );
}

daemonTest('a gated page loads with the bearer attached on the location origin', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  await withServer(gated('SECRET-CONTENT'), async aUrl => {
    const nav = await daemon.send({
      protocol: 1,
      command: 'navigate',
      url: aUrl,
      ...authFor(aUrl),
    });
    assert.equal(nav.ok, true, JSON.stringify(nav));
    const body = await daemon.send({
      protocol: 1,
      command: 'evaluate',
      expression: 'document.body.textContent',
      ...authFor(aUrl),
    });
    assert.ok(String(body.result).includes('SECRET-CONTENT'), JSON.stringify(body));
  });
});

daemonTest('a cross-origin fetch is stripped of the bearer yet completes', { timeout: 30000 }, async daemons => {
  // Mutation-resistant: the page sets Authorization itself and fixture B answers
  // the CORS preflight, so a deleted strip branch would let the bearer reach B.
  const daemon = await daemons.startDaemon();
  const bSeen = [];
  await withServer(corsRecorder(bSeen), async bUrl => {
    await withServer(callsB(bUrl), async aUrl => {
      await daemon.send({
        protocol: 1,
        command: 'navigate',
        url: aUrl,
        ...authFor(aUrl),
      });
      const res = await daemon.send({
        protocol: 1,
        command: 'evaluate',
        expression: 'window.fetchB()',
        ...authFor(aUrl),
      });
      assert.equal(res.result, 200, JSON.stringify(res));
      const gets = bSeen.filter(entry => entry.method === 'GET');
      assert.ok(gets.length > 0, `B saw no GET: ${JSON.stringify(bSeen)}`);
      assert.ok(
        gets.every(entry => entry.authorization !== `Bearer ${BEARER}`),
        JSON.stringify(bSeen)
      );
    });
  });
});

daemonTest('a cross-origin navigate carries no bearer to the off-site origin', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  const bSeen = [];
  await withServer(recorder(bSeen), async bUrl => {
    // The location is declared as a different origin; navigating straight to B
    // plays a followed external link. The header keys to the declared location,
    // not the navigate target, so B is reached without it.
    const declaredLocation = 'http://127.0.0.1:1/';
    const res = await daemon.send({
      protocol: 1,
      command: 'navigate',
      url: bUrl,
      ...authFor(declaredLocation),
    });
    assert.equal(res.ok, true, JSON.stringify(res));
    assert.ok(
      bSeen.every(entry => entry.authorization !== `Bearer ${BEARER}`),
      JSON.stringify(bSeen)
    );
  });
});

daemonTest('a cross-origin redirect does not leak the header to the target', { timeout: 30000 }, async daemons => {
  // The regression test for the redirect leak: Playwright's route.continue
  // carried its header override onto every later hop, so the bearer reached
  // the cross-origin target. Each Fetch hop is judged and authenticated alone.
  const daemon = await daemons.startDaemon();
  const bSeen = [];
  await withServer(recorder(bSeen), async bUrl => {
    await withServer(redirectTo(bUrl), async aUrl => {
      const res = await daemon.send({
        protocol: 1,
        command: 'navigate',
        url: aUrl,
        ...authFor(aUrl),
      });
      assert.equal(res.ok, true, JSON.stringify(res));
      assert.ok(
        bSeen.every(entry => entry.authorization !== `Bearer ${BEARER}`),
        JSON.stringify(bSeen)
      );
    });
  });
});

daemonTest('a same-origin subresource fired during a following command stays authenticated', { timeout: 30000 }, async daemons => {
  // The subresource is dispatched inside a following `evaluate` that carries the
  // auth fields, so it fires deterministically while the daemon's per-request
  // auth state is set. Because that state is cleared at request end, a mutant
  // that authenticated `navigate` only would strip this fetch.
  const daemon = await daemons.startDaemon();
  const aSeen = [];
  await withServer(firesLate(aSeen, '/late'), async aUrl => {
    await daemon.send({
      protocol: 1,
      command: 'navigate',
      url: aUrl,
      ...authFor(aUrl),
    });
    const res = await daemon.send({
      protocol: 1,
      command: 'evaluate',
      expression: 'window.fireLate()',
      ...authFor(aUrl),
    });
    assert.equal(res.result, 200, JSON.stringify(res));
    const late = aSeen.filter(entry => entry.path === '/late');
    assert.ok(late.length > 0, `no /late request recorded: ${JSON.stringify(aSeen)}`);
    assert.ok(
      late.every(entry => entry.authorization === `Bearer ${BEARER}`),
      JSON.stringify(aSeen)
    );
  });
});

daemonTest('a header declared without a location warns and strips', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  const aSeen = [];
  await withServer(recorder(aSeen), async aUrl => {
    await daemon.send({
      protocol: 1,
      command: 'navigate',
      url: aUrl,
      auth_header: AUTH_HEADER,
    });
    assert.ok(
      aSeen.every(entry => entry.authorization !== `Bearer ${BEARER}`),
      JSON.stringify(aSeen)
    );
    await new Promise(r => setTimeout(r, 150));
    const log = daemon.stderr();
    assert.ok(log.includes('no location origin resolved'), log);
    assert.ok(!log.includes(BEARER), 'the warning must not carry the header value');
  });
});

daemonTest('a warm daemon does not bleed a prior crawl auth onto an unconfigured re-crawl', { timeout: 30000 }, async daemons => {
  // Same origin both times: a design that pinned origin and header across
  // requests would still attach on the second, unconfigured crawl.
  const daemon = await daemons.startDaemon();
  const aSeen = [];
  await withServer(recorder(aSeen), async aUrl => {
    await daemon.send({
      protocol: 1,
      command: 'navigate',
      url: aUrl,
      ...authFor(aUrl),
    });
    const afterFirst = aSeen.length;
    assert.ok(
      aSeen.slice(0, afterFirst).some(entry => entry.authorization === `Bearer ${BEARER}`),
      `first crawl should attach: ${JSON.stringify(aSeen)}`
    );
    await daemon.send({ protocol: 1, command: 'navigate', url: aUrl });
    const second = aSeen.slice(afterFirst);
    assert.ok(second.length > 0, 'second navigate recorded nothing');
    assert.ok(
      second.every(entry => entry.authorization !== `Bearer ${BEARER}`),
      JSON.stringify(second)
    );
  });
});

daemonTest('a refused origin is still blocked with the auth-header route installed', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  const res = await daemon.send({
    protocol: 1,
    command: 'navigate',
    url: INTERNAL_URL,
    ...authFor(INTERNAL_URL),
  });
  assert.equal(res.error, 'navigation-refused', JSON.stringify(res));
  assert.equal(res.details.classification, 'link-local');
});

const BROWSER_THAT_NEVER_ANSWERS = '#!/bin/sh\nexec cat <&3 >/dev/null\n';

function failureOf(command) {
  return command.then(
    answer => assert.fail(`the daemon answered ${JSON.stringify(answer)}`),
    failure => failure
  );
}

async function launchedOrEnded(daemon, command) {
  let ended = false;
  const markEnded = () => {
    ended = true;
  };
  command.then(markEnded, markEnded);
  while (!ended && !daemon.stderr().includes('<launched>')) {
    await sleep(25);
  }
}

daemonTest('a cold start that fails mid-launch carries the browser launch log and no secret', { timeout: 30000 }, async daemons => {
  const environmentSecret = 'environmentsecretenvironmentsecr';
  const scratch = await daemons.tmpDir();
  const browser = resolve(scratch, 'browser');
  writeFileSync(browser, BROWSER_THAT_NEVER_ANSWERS, { mode: 0o755 });
  const daemon = await daemons.startDaemon({
    ACCELERATOR_DESIGN_BROWSER_EXECUTABLE: browser,
    TMPDIR: scratch,
    SECRET_IN_THE_ENVIRONMENT: environmentSecret,
  });

  const pending = failureOf(
    daemon.send({ protocol: 1, command: 'navigate', url: INTERNAL_URL, ...authFor(INTERNAL_URL) })
  );
  await launchedOrEnded(daemon, pending);
  const browserPids = descendantsOf(daemon.pid, readProcessAncestry({ limitMs: 5000 })).map(({ pid }) => pid);
  daemon.kill('SIGKILL');

  const { phase, message } = await pending;
  assert.equal(phase, 'cold-start', message);
  assert.match(message, /^ {2}\d{4}-\d\d-\d\dT[\d:.]+Z pw:browser <launching> /m);
  assert.match(message, /^ {2}\d{4}-\d\d-\d\dT[\d:.]+Z pw:browser <launched> pid=\d+$/m);
  assert.deepEqual(browserPids, [Number(/<launched> pid=(\d+)$/m.exec(message)[1])]);
  for (const secret of [environmentSecret, TEST_TOKEN, BEARER]) {
    assert.ok(!message.includes(secret), 'the evidence carries a secret');
  }
});
