export function recordingClock() {
  const timers = [];

  function record(kind, delayMs, arm) {
    const timer = { kind, delayMs, ended: null, handle: null };
    timer.handle = arm(timer);
    timers.push(timer);
    return timer.handle;
  }

  function clear(handle) {
    clearTimeout(handle);
    const timer = timers.find(armed => armed.handle === handle);
    if (timer) timer.ended ??= 'cleared';
  }

  return {
    setTimeout: (act, delayMs) =>
      record('timeout', delayMs, timer =>
        setTimeout(() => {
          timer.ended = 'fired';
          act();
        }, delayMs)
      ),
    setInterval: (act, delayMs) =>
      record('interval', delayMs, () => setInterval(act, delayMs)),
    clearTimeout: clear,
    clearInterval: clear,
    monotonicNow: () => performance.now(),
    timers: () => timers.map(({ kind, delayMs, ended }) => ({ kind, delayMs, ended })),
  };
}

// Its intervals always run in real time: the supervisor's one interval polls
// for what a real process does, whatever the clock reads.
export function manualClock() {
  const timeouts = new Set();
  let stoodAtMs = 0;
  let ranOnSinceMs = null;

  const isRunning = () => ranOnSinceMs !== null;

  function monotonicNow() {
    if (!isRunning()) return stoodAtMs;
    return stoodAtMs + performance.now() - ranOnSinceMs;
  }

  function fire(timeout) {
    timeouts.delete(timeout);
    timeout.act();
  }

  function countDown(timeout) {
    timeout.countdown = setTimeout(
      () => fire(timeout),
      timeout.dueAtMs - monotonicNow()
    );
  }

  function clear(handle) {
    clearTimeout(handle);
    clearTimeout(handle?.countdown);
    timeouts.delete(handle);
  }

  function nextDueBy(targetMs) {
    return [...timeouts]
      .filter(({ dueAtMs }) => dueAtMs <= targetMs)
      .toSorted((one, other) => one.dueAtMs - other.dueAtMs)
      .at(0);
  }

  return {
    monotonicNow,
    setTimeout(act, delayMs) {
      const timeout = { act, dueAtMs: monotonicNow() + delayMs };
      timeouts.add(timeout);
      if (isRunning()) countDown(timeout);
      return timeout;
    },
    setInterval: (act, delayMs) => setInterval(act, delayMs),
    clearTimeout: clear,
    clearInterval: clear,
    advanceBy(ms) {
      if (isRunning()) throw new Error('a clock that runs on cannot be advanced');
      const targetMs = stoodAtMs + ms;
      for (let due = nextDueBy(targetMs); due; due = nextDueBy(targetMs)) {
        stoodAtMs = due.dueAtMs;
        fire(due);
      }
      stoodAtMs = targetMs;
    },
    runOn() {
      if (isRunning()) return;
      ranOnSinceMs = performance.now();
      timeouts.forEach(countDown);
    },
    standStill() {
      stoodAtMs = monotonicNow();
      ranOnSinceMs = null;
      for (const { countdown } of timeouts) clearTimeout(countdown);
    },
  };
}
