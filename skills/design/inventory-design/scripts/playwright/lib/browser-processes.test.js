import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';

import { describeBrowserProcesses, readBrowserProcessesOf } from '../browser-processes.js';
import { CONTENTION_ALLOWANCE_MS } from './__fixtures__/test-timing.js';

const ON_MACOS = {
  daemon: 21752,
  table: `
    1     0     1 Ss     3:12.01 02-03:04:05 launchd         
21752 21612 21003 S      0:00.28    00:04 node            
21826 21752 21826 Ss     0:00.09    00:04 chrome-headless-
22432 21826 21826 S      0:00.03    00:03 chrome-headless-
22435 21826 21826 S      0:00.02    00:03 chrome-headless-
30000     1 30000 R      9:59.99 01:00:00 Google Chrome He
`,
  commandLines: `
21826 /cache/browser/chrome-headless-shell --disable-sync --proxy=user:password --no-startup-window
22432 /cache/browser/chrome-headless-shell --type=gpu-process --no-sandbox
22435 /cache/browser/chrome-headless-shell --type=utility --utility-sub-type=network.mojom.NetworkService
`,
};

const ON_LINUX = {
  daemon: 1,
  table: `
      1       0       1 S 00:00:00       00:04 bash
     11       1       1 S 00:00:00       00:04 chrome-headless
     12       1       1 R 00:00:04       00:04 bash
     15      11       1 S 00:00:00       00:03 chrome-headless
     43      11       1 S 00:00:00       00:03 chrome-headless
`,
  commandLines: `
     11 /ms-playwright/chrome-headless-shell --headless --remote-debugging-pipe
     12 /usr/bin/bash -c while :; do :; done
     15 /ms-playwright/chrome-headless-shell --type=zygote --no-zygote-sandbox --headless
     43 /ms-playwright/chrome-headless-shell --type=utility --utility-sub-type=network.mojom.NetworkService
`,
};

const NEVER_ANSWERS = 'exec sleep 600';

function answering(text) {
  return `cat <<'RECORDED'\n${text.replace(/^\n|\n$/g, '')}\nRECORDED`;
}

function withPs({ table, commandLines }, examine) {
  const dir = mkdtempSync(resolve(tmpdir(), 'browser-processes-'));
  const ps = resolve(dir, 'ps');
  writeFileSync(ps, `#!/bin/sh\ncase "$*" in\n*args=*)\n${commandLines}\n;;\n*)\n${table}\n;;\nesac\n`, { mode: 0o755 });
  try {
    return examine(ps);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

function describedFrom({ daemon, table, commandLines }) {
  return withPs({ table: answering(table), commandLines: answering(commandLines) }, ps =>
    describeBrowserProcesses(readBrowserProcessesOf(daemon, { ps, limitMs: CONTENTION_ALLOWANCE_MS }))
  );
}

describe("the processes of a daemon's browser", { concurrency: true }, () => {
  test('are described from what ps prints on macOS, without their arguments or any other process', () => {
    assert.deepEqual(describedFrom(ON_MACOS), [
      'browser processes (pid, state, CPU time, elapsed time, name, Chromium type):',
      '  21826  Ss (asleep)  CPU 0:00.09  elapsed 00:04  chrome-headless-  -',
      '  22432  S (asleep)  CPU 0:00.03  elapsed 00:03  chrome-headless-  gpu-process',
      '  22435  S (asleep)  CPU 0:00.02  elapsed 00:03  chrome-headless-  utility',
    ]);
  });

  test('are described from what ps prints on Linux', () => {
    assert.deepEqual(describedFrom(ON_LINUX), [
      'browser processes (pid, state, CPU time, elapsed time, name, Chromium type):',
      '  11  S (asleep)  CPU 00:00:00  elapsed 00:04  chrome-headless  -',
      '  12  R (running or ready to run)  CPU 00:00:04  elapsed 00:04  bash  -',
      '  15  S (asleep)  CPU 00:00:00  elapsed 00:03  chrome-headless  zygote',
      '  43  S (asleep)  CPU 00:00:00  elapsed 00:03  chrome-headless  utility',
    ]);
  });

  for (const state of ['D', 'U']) {
    test(`say no more than ps does of the state ${state}`, () => {
      const [, line] = describedFrom({
        daemon: 1,
        table: `      1       0       1 S 00:00:00       00:04 node\n     11       1       1 ${state} 00:00:00       00:04 chrome-headless`,
        commandLines: '     11 /cache/browser/chrome-headless-shell --headless',
      });

      assert.match(line, new RegExp(`^ {2}11 {2}${state} \\(in an uninterruptible wait, often for a disk\\) `));
    });
  }

  test('are none when the daemon has started nothing', () => {
    assert.deepEqual(describedFrom({ ...ON_MACOS, daemon: 22435 }), ['browser processes: none']);
  });

  for (const [how, table] of [
    ['is no longer there', ON_LINUX.table],
    ['is a zombie', `${ON_LINUX.table.trimEnd()}\n     99       1       1 Z 00:00:00       00:04 node\n`],
  ]) {
    test(`cannot be read once the daemon ${how}`, () => {
      assert.throws(() => describedFrom({ ...ON_LINUX, table, daemon: 99 }), /^Error: the daemon has gone$/);
    });
  }

  test('are given up when ps outlasts the limit', { timeout: CONTENTION_ALLOWANCE_MS }, () => {
    withPs({ table: NEVER_ANSWERS, commandLines: NEVER_ANSWERS }, ps => {
      assert.throws(() => readBrowserProcessesOf(1, { ps, limitMs: 200 }), /^Error: ps gave no answer within 200ms$/);
    });
  });

  for (const [how, commandLines, limitMs] of [
    ['fails', 'exit 1', CONTENTION_ALLOWANCE_MS],
    ['uses up the limit', NEVER_ANSWERS, 2000],
  ]) {
    test(`are described without their types when reading the types ${how}`, { timeout: 2 * CONTENTION_ALLOWANCE_MS }, () => {
      const lines = withPs({ table: answering(ON_LINUX.table), commandLines }, ps =>
        describeBrowserProcesses(readBrowserProcessesOf(11, { ps, limitMs }))
      );

      assert.deepEqual(lines.slice(1), [
        '  15  S (asleep)  CPU 00:00:00  elapsed 00:03  chrome-headless  type unknown',
        '  43  S (asleep)  CPU 00:00:00  elapsed 00:03  chrome-headless  type unknown',
      ]);
    });
  }

  test("are read by this system's own ps", { timeout: 2 * CONTENTION_ALLOWANCE_MS }, async () => {
    const child = spawn(process.execPath, ['-e', 'setInterval(() => {}, 1e9)', '--', '--type=renderer'], { stdio: 'ignore' });
    try {
      const lines = describeBrowserProcesses(readBrowserProcessesOf(process.pid, { limitMs: CONTENTION_ALLOWANCE_MS }));

      const own = lines.find(line => line.startsWith(`  ${child.pid} `));
      assert.match(own, /^ {2}\d+ {2}\S+ \([a-z ]+\) {2}CPU [\d:.]+ {2}elapsed [\d:-]+ {2}\S.* {2}renderer$/, lines.join('\n'));
    } finally {
      child.kill('SIGKILL');
    }
  });
});
