import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { resolve } from 'node:path';

import { describeMachineUptime, readBrowserWaitOf } from '../browser-wait.js';
import { holdStill } from './__fixtures__/daemon-processes.js';
import { CONTENTION_ALLOWANCE_MS, eventually } from './__fixtures__/test-timing.js';

const SAMPLED = `Analysis of sampling chrome-headless-shell (pid 18352) every 1 millisecond
Process:         chrome-headless-shell [18352]
Path:            /Users/someone/browser/chrome-headless-shell
Parent Process:  node [18300]

Call graph:
    796 Thread_1   DispatchQueue_1: com.apple.main-thread  (serial)
    + 796 start  (in dyld) + 6992  [0x1887c54e4]
    +   796 mach_msg2_trap  (in libsystem_kernel.dylib) + 8  [0x188b4cc34]
    796 Thread_2: Chrome_IOThread
      796 kevent64  (in libsystem_kernel.dylib) + 8  [0x188b58ba8]

Total number in stack (recursive counted multiple, when >=5):

Sort by top of stack, same collapsed (when >= 5):
        kevent64  (in libsystem_kernel.dylib)        796
        mach_msg2_trap  (in libsystem_kernel.dylib)        796

Binary Images:
       0x100ccc000 -        0x100ccca03 +chrome-headless-shell (329) <33918918> /Users/someone/browser/chrome-headless-shell
`;

function withScratch(examine) {
  const dir = mkdtempSync(resolve(tmpdir(), 'browser-wait-'));
  try {
    return examine(dir);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

function sampledBy(script, { limitMs = CONTENTION_ALLOWANCE_MS } = {}) {
  return withScratch(dir => {
    const sample = resolve(dir, 'sample');
    writeFileSync(sample, `#!/bin/sh\n${script}\n`, { mode: 0o755 });
    return readBrowserWaitOf(18352, { platform: 'darwin', sample, limitMs });
  });
}

function printing(text) {
  return `cat <<'RECORDED'\n${text}\nRECORDED`;
}

function namedWaitOf(pid) {
  try {
    return !['', '0'].includes(readFileSync(`/proc/${pid}/wchan`, 'utf8').trim());
  } catch {
    return false;
  }
}

function isHeldStill(pid) {
  const { stdout } = spawnSync('ps', ['-o', 'state=', '-p', String(pid)], { encoding: 'utf8' });
  return stdout.trim().startsWith('T');
}

function onLinux(files) {
  return withScratch(dir => {
    mkdirSync(resolve(dir, '18352'));
    for (const [name, content] of Object.entries(files)) {
      writeFileSync(resolve(dir, '18352', name), content);
    }
    return readBrowserWaitOf(18352, { platform: 'linux', procDir: dir, limitMs: CONTENTION_ALLOWANCE_MS });
  });
}

describe('what a browser waits for', { concurrency: true }, () => {
  test('is where its threads stand on macOS, without its path or its images', () => {
    assert.deepEqual(sampledBy(printing(SAMPLED)), [
      'browser 18352 sampled for 1 s, each thread down to what it waits in:',
      '  796 Thread_1   DispatchQueue_1: com.apple.main-thread  (serial)',
      '  + 796 start  (in dyld) + 6992',
      '  +   796 mach_msg2_trap  (in libsystem_kernel.dylib) + 8',
      '  796 Thread_2: Chrome_IOThread',
      '    796 kevent64  (in libsystem_kernel.dylib) + 8',
      '  Sort by top of stack, same collapsed (when >= 5):',
      '      kevent64  (in libsystem_kernel.dylib)        796',
      '      mach_msg2_trap  (in libsystem_kernel.dylib)        796',
    ]);
  });

  test('is sampled from that process alone, for one second', () => {
    const [, first] = sampledBy(`echo 'Call graph:'; echo "    $1 $2"`);

    assert.equal(first, '  18352 1');
  });

  test('is cut to its first 60 lines of threads and 15 of their ends, each of at most 160 characters', () => {
    const many = Array.from({ length: 100 }, (_, index) => `    ${index} ${'x'.repeat(500)}`).join('\n');
    const lines = sampledBy(printing(`Call graph:\n${many}\n\nSort by top of stack:\n${many}\n\nBinary Images:`));

    assert.equal(lines.length, 1 + 60 + 1 + 15 + 1);
    assert.equal(lines[61], '  [40 lines left out]');
    assert.equal(lines.at(-1), '  [86 lines left out]');
    assert.ok(lines.every(line => line.length <= 160));
  });

  test('names no home folder', () => {
    const [, line] = sampledBy(printing(`Call graph:\n    1 main  (in ${homedir()}/a/browser) + 8`));

    assert.equal(line, '  1 main  (in ~/a/browser) + 8');
  });

  for (const [how, script, message] of [
    ['refuses', "echo 'Sampling process' >&2; echo 'sample[1]: sample cannot examine process 18352' >&2; exit 255", 'sample[1]: sample cannot examine process 18352'],
    ['fails silently', 'exit 3', 'sample ended with status 3'],
    ['shows no threads', 'echo nothing', 'sample showed no call graph'],
    [`names the home folder as it refuses`, `echo '${homedir()}/a: refused' >&2; exit 1`, '~/a: refused'],
  ]) {
    test(`cannot be read, for one stated reason, when sample ${how}`, () => {
      assert.throws(() => sampledBy(script), { message });
    });
  }

  test('cannot be read when there is no sample', () => {
    assert.throws(
      () => readBrowserWaitOf(18352, { platform: 'darwin', sample: '/nowhere/sample', limitMs: CONTENTION_ALLOWANCE_MS }),
      { message: 'sample could not be started (ENOENT)' }
    );
  });

  test('is given up when sample outlasts the limit', { timeout: CONTENTION_ALLOWANCE_MS }, () => {
    assert.throws(() => sampledBy('exec sleep 600', { limitMs: 200 }), { message: 'sample gave no answer within 200ms' });
  });

  test('is where its main thread sleeps in the kernel on Linux', () => {
    assert.deepEqual(onLinux({ wchan: 'do_epoll_wait' }), ['browser 18352 waits in do_epoll_wait']);
  });

  test('includes the kernel stack on Linux where that can be read', () => {
    assert.deepEqual(onLinux({ wchan: 'do_epoll_wait', stack: '[<0>] ep_poll+0x1\n[<0>] do_epoll_wait+0x2\n' }), [
      'browser 18352 waits in do_epoll_wait',
      '  [<0>] ep_poll+0x1',
      '  [<0>] do_epoll_wait+0x2',
    ]);
  });

  for (const [how, files] of [
    ['names no wait', { wchan: '0' }],
    ['shows nothing', {}],
  ]) {
    test(`is left out on Linux when the kernel ${how}`, () => {
      assert.deepEqual(onLinux(files), []);
    });
  }

  test('is left out on any other system', () => {
    assert.deepEqual(readBrowserWaitOf(18352, { platform: 'freebsd', limitMs: CONTENTION_ALLOWANCE_MS }), []);
  });

  test("is read by this system's own means from a process held still", { timeout: 5 * CONTENTION_ALLOWANCE_MS }, async () => {
    const held = spawn('/bin/sleep', ['600'], { detached: true, stdio: 'ignore' });
    try {
      holdStill(held.pid);
      await eventually(() => isHeldStill(held.pid), CONTENTION_ALLOWANCE_MS, 'the process was not held still');
      const lines = readBrowserWaitOf(held.pid, { limitMs: 3 * CONTENTION_ALLOWANCE_MS });

      if (process.platform === 'darwin') assert.match(lines[1], /^  \d+ Thread_\d+/);
      else assert.equal(lines.length > 0, namedWaitOf(held.pid), lines.join('\n'));
    } finally {
      held.kill('SIGKILL');
    }
  });
});

describe('the uptime of the machine', () => {
  test('is stated in whole seconds', () => {
    assert.match(describeMachineUptime(), /^machine uptime: \d+ s$/);
    assert.equal(describeMachineUptime(() => 331.9), 'machine uptime: 331 s');
  });

  test('takes one line when the system refuses it', () => {
    const refused = () => {
      throw new Error('uv_uptime returned EPERM');
    };

    assert.equal(describeMachineUptime(refused), 'machine uptime: could not be read (uv_uptime returned EPERM)');
  });
});
