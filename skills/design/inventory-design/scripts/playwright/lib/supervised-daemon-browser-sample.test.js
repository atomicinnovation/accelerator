import { describe, test } from 'node:test';
import assert from 'node:assert/strict';

import { readBrowserWaitOf } from '../browser-wait.js';
import { failureOfAHeldBrowser, HELD_BROWSER_CASE_TIMEOUT_MS } from './__fixtures__/held-browser.js';
import { CONTENTION_ALLOWANCE_MS } from './__fixtures__/test-timing.js';

// Alone in its suite: the reading holds the event loop for seconds, and would
// delay the deadlines of the cases beside it.
describe('a cold start that fails shows what its browser waits for', () => {
  test("read by this system's own means", { timeout: HELD_BROWSER_CASE_TIMEOUT_MS }, async () => {
    const { failure, browser } = await failureOfAHeldBrowser({
      readBrowserWait: pid => readBrowserWaitOf(pid, { limitMs: 2 * CONTENTION_ALLOWANCE_MS }),
    });

    if (process.platform === 'darwin') assert.match(failure.message, new RegExp(`^browser ${browser} sampled for 1 s`, 'm'));
    assert.match(failure.message, /^machine uptime: \d+ s$/m);
  });
});
