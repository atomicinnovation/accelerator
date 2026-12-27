---
type: "pr-review"
id: "345-review-1"
title: "[draft-p8yba0] Count the design-automation daemon's idle time from its last activity"
date: "2026-12-26T15:59:09+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:345"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "safety", "architecture", "test-coverage", "code-quality", "documentation"]
review_number: 1
pr_number: 345
tags: ["design-automation", "daemon", "idle-timer"]
last_updated: "2026-12-26T15:59:09+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #345 - [draft-p8yba0] Count the design-automation daemon's idle time from its last activity

**Verdict:** COMMENT

The fix is sound where it was aimed. Counting in-flight requests from authentication to the response's `close` removes the mid-command idle stop. The count cannot go negative, there is no race between a request ending and the idle check on the single-threaded loop, and the stop record now carries enough to judge a stop on its own. The open question is the other side of the PR's own trade-off. The idle timer used to be the last backstop for a running command, and taking it away exposes two gaps: an overlap that cancels the one shared wall-clock timer, and an HTTP-pipelining path that leaks the count (confirmed on Node 22.23.4). Either can leave a daemon running indefinitely. Neither is critical, but the first is reachable from the skill's own parallel browser analysers.

### Cross-Cutting Themes

- **What bounds a running command now** (flagged by: correctness, architecture, safety, documentation): with idle disarmed in flight, the wall clock must bound everything, but it is one shared slot, is armed only after `ensurePage`, and the client has no timeout. PROTOCOL.md states firmer bounds than the code gives.
- **Request lifetime vs operation lifetime** (flagged by: architecture, documentation, correctness): "in flight" follows the HTTP response, so an abandoned command keeps running uncounted, and a wall-clock stop's record counts the request the backstop just answered.

### Tradeoff Analysis

- **Liveness vs bounded lifetime**: the PR rightly favours not killing commands (the user's documented decision). Keeping that and restoring a hard bound needs a per-request backstop, or a daemon-wide ceiling on time in flight, rather than bringing back idle-while-busy.

### Strengths

- ✅ Small, domain-named idle functions (`armIdleTimer`, `disarmIdleTimer`, `stopIfIdleBudgetSpent`, `requestArrived`, `requestEnded`) make the rule readable from the code.
- ✅ One `res.once('close')` registered before the body is read balances every non-pipelined ending: answer, invalid-JSON 400, wall-clock backstop, client gone, Node's request timeout. No per-path bookkeeping.
- ✅ Re-checking the remaining budget when the timer fires stops an early libuv firing from stopping the daemon early.
- ✅ Unauthenticated traffic is not counted. Wall-clock, signal and `daemon-stop` shutdowns are unchanged, and `shutdown()` stays idempotent, so an idle timer re-armed during shutdown is harmless.
- ✅ The fake browser plugs into the existing `ACCELERATOR_PLAYWRIGHT_NS_ROOT` seam and rejects pending evaluations on close, as Playwright does, so the red runs fail deterministically. The lower bounds compare times the daemon itself recorded.
- ✅ The stop-record fields are additive, documented, and never parsed by the launcher.
- ✅ Production gains directly: a slow cold start or a long command near the wall clock no longer loses its daemon to the 600 s idle timer.

### General Findings

- 🔵 **Correctness**: a `wall-clock` stop record always shows `requests_in_flight` of at least 1, because the backstop calls `shutdown` before its own response's `close` fires. Note this in the PROTOCOL.md table.
- 🔵 **Test Coverage**: the re-arm branch of `stopIfIdleBudgetSpent` runs only when libuv's loop time happens to lag, and the no-traffic test still allows `budget - TIMER_GRANULARITY_MS`. Tighten that bound to `budget`, or pin the branch with an injected clock.
- 🔵 **Test Coverage**: there is no unit-lane test of a `wall-clock` stop record's shape (`op`, `wall_clock_ms`, `requests_in_flight`). It is cheap with the fake browser and `EVALUATION_THAT_NEVER_SETTLES`.
- 🔵 **Code Quality**: the idle rule is three closure variables with `Date.now`/`setTimeout` built in, so it can only be tested by forking processes and waiting. If this area changes again, consider a small idle-lifetime object with an injected clock.

### Additional Findings

- 🔵 `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js:259` — the 2000 ms budgets leave a thin window before the first request on a contended runner (test-coverage)
- 🔵 `skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js:328` — the `notEqual(..., 'navigation-refused')` assertion would also accept a `wall-clock-exceeded` envelope that lost the 2000 ms grace race (test-coverage)
- 🔵 `skills/design/inventory-design/scripts/playwright/lib/daemon.js:133` — `shutdown` calls `clearTimeout` directly instead of the new `disarmIdleTimer()`/`disarmWallClock()` (code-quality)
- 🔵 `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js:162` — the repeated `120000` literal deserves a name such as `BUDGET_THAT_NEVER_RUNS_OUT` (code-quality)
- 🔵 `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js:1` — the header comment's first sentence restates the `describe` name (code-quality)
- 🔵 `skills/design/inventory-design/PROTOCOL.md:713` — the idle semantics are packed into one table cell; a short "Daemon lifetime" subsection would scan better (documentation)

## Inline Comments

### `skills/design/inventory-design/scripts/playwright/lib/daemon.js:183-193` — Overlapping blocking commands clobber the one wall-clock timer, so a hung command is no longer bounded at all
**Severity**: major | **Confidence**: medium | **Lens**: Correctness + Architecture

🟡 **Correctness / Architecture**

While any request is in flight the idle timer is now disarmed, so the wall-clock backstop is the only thing left that bounds a running command. But `wallClockTimer` is a single slot shared by every request. When blocking command B overlaps blocking command A, `armWallClock` calls `clearTimeout(wallClockTimer)` and cancels A's backstop. When B finishes, `disarmWallClock()` clears the slot entirely.

Take an A that ignores its own timeout, such as `evaluate` (no Playwright timeout is passed) on a page whose promise never settles: the case the backstop exists for. After B ends, A has no backstop. `requestsInFlight` stays at 1 or more, so the idle timer is never armed. Neither `lib/client.js` nor the executor sets a request timeout, so the daemon, Chromium and the auth-bearing context live until the caller's process is killed. Before this PR, the idle timer that B's arrival reset would still have stopped the daemon `IDLE_MS` later.

This happens in production. SKILL.md step 8 spawns browser analyser agents in parallel against one slot, and the launcher's lock covers spawning only, not dispatch. It also makes the new PROTOCOL.md sentence "while a command runs, the wall-clock budget bounds it" untrue under concurrency.

**Suggestion**: give each blocking request its own backstop (a timer in the request's closure, cleared in its `finally` or on its response's `close`), or serialise blocking dispatch. Add a lifetime test in which an overlapping request finishes first and the earlier never-settling evaluation still ends in `wall-clock-exceeded`.

---

### `skills/design/inventory-design/scripts/playwright/lib/daemon.js:587` — A pipelined request whose connection drops never emits close, so the in-flight count leaks for good
**Severity**: minor | **Confidence**: high | **Lens**: Correctness

🔵 **Correctness**

The count stays balanced only if every accepted response emits `close`. With HTTP/1.1 pipelining that is not true. Node runs the handler for the second request on a keep-alive socket at once, but queues its `ServerResponse` until the first finishes. If the client then drops the socket, the queued response never emits `close`.

I confirmed this on the repo's pinned Node (v22.23.4) with a plain `createServer` that mirrors `requestArrived`/`requestEnded`. Two pipelined POSTs, `/a` hanging, socket destroyed after 300 ms: `arrived /a 1`, `arrived /b 2`, `closed /a 1`, `final inFlight 1`. It leaks the same way whether or not `/b` has already called `res.end`.

A leaked count means the idle timer is never armed again. Only a later blocking command's wall clock, or a signal, would ever stop the daemon. Reaching this needs the token, so it takes a same-uid client that pipelines (`lib/client.js` does not). That is why it is minor, but it is the one way found for the count to stay above zero forever.

**Suggestion**: end the request on whichever of `res` `close` and `req` `close` comes first, guarded so it decrements only once. Alternatively, refuse a request that arrives while its connection already has one in flight (answer with `Connection: close`). Add a lifetime test with a raw socket that pipelines two requests and then drops.

---

### `skills/design/inventory-design/scripts/playwright/lib/daemon.js:183-187` — Browser setup after chromium.launch is now bounded only by the client giving up
**Severity**: minor | **Confidence**: medium | **Lens**: Safety

🔵 **Safety**

`requestArrived` disarms the idle timer for the whole request, but the wall clock is armed only in `onBrowserReady`, after `ensurePage()` resolves. Inside `ensurePage`, only `chromium.launch` has a timeout (Playwright's default of 180 s). `browser.newContext`, `ctx.newPage` and `interceptRequests` have none. If Chromium launches and then wedges, the daemon and browser stay up for as long as the client stays connected, and the client sets no timeout. Before this PR the 600 s idle timer ended that state. Now the only bound is outside the daemon, such as the Bash tool's timeout killing `run.js`.

**Suggestion**: put a deadline on all of `ensurePage` (race it against a timer that discards the browser), or give `callRemote` a request timeout. Then match the PROTOCOL.md wording to whatever bound applies (see the comment there).

---

### `skills/design/inventory-design/scripts/playwright/lib/daemon.js:162-179` — Idle arithmetic moved from a monotonic timer to Date.now(): clock steps extend the budget, and an oversized budget spins
**Severity**: minor | **Confidence**: medium | **Lens**: Correctness + Safety

🔵 **Correctness / Safety**

The old `setTimeout(IDLE_MS)` ran on Node's monotonic clock. `idleBudgetRemaining()` now measures elapsed time with `Date.now()`. If the system clock steps backwards during an idle period (an NTP correction, a VM resuming, a manual change), the timer fires on time, sees budget left, and re-arms for the size of the step. An idle daemon and its auth context then outlive `IDLE_MS` by that amount.

Separately, Node clamps a delay above 2^31-1 ms to 1 ms. With a remaining budget that large (an oversized `ACCELERATOR_PLAYWRIGHT_IDLE_MS` set by hand, or a step back of about 25 days), `stopIfIdleBudgetSpent` re-arms every millisecond and logs a `TimeoutOverflowWarning` each time. The old code simply stopped.

**Suggestion**: do the budget sums on `performance.now()`, keeping a `Date.now()` stamp only for `last_activity_at_ms` in the record. Cap the armed delay, e.g. `Math.min(idleBudgetRemaining(), IDLE_MS)`.

---

### `skills/design/inventory-design/PROTOCOL.md:713` — The running-command bounds are overstated and their values are left unstated
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

🔵 **Documentation**

The new `ACCELERATOR_PLAYWRIGHT_IDLE_MS` text names three bounds on a running command. Each is weaker than it reads:

- **Wall clock**: one shared timer, so it holds only while blocking commands do not overlap (see the `daemon.js` comment at line 183).
- **"Browser acquisition is bounded by Playwright's own launch timeout"**: this covers only `chromium.launch`. `newContext`, `newPage` and interception setup in `ensurePage` have no bound.
- **Values**: neither the launch timeout nor `server.requestTimeout` is set in `daemon.js`, so they are inherited defaults (Playwright's 180 s, Node 18+'s 300 s) that move with upgrades. The row warns readers to consider auth-context exposure but gives them no numbers to size it with.

Also, a client that disconnects ends its request at once, so the idle period can run, and an idle stop can close the browser, while a command is still executing. The PR description says this, but PROTOCOL.md does not. As written, the row ("never runs while a request is in flight") would lead someone reading an `idle` record with `requests_in_flight: 0` to think that cannot happen.

**Suggestion**: state the values and their sources (or set them explicitly in code), narrow "browser acquisition" to "launching Chromium", and add one sentence on abandoned requests.

---

### `skills/design/inventory-design/scripts/playwright/lib/daemon.js:587` — No test pins that an unauthenticated request neither counts as in flight nor restarts the idle period
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

🔵 **Test Coverage**

That `requestArrived(res)` sits after `authenticate(req)` is what keeps unauthenticated local traffic from extending the auth-bearing context's lifetime. No test sends a refused request. If the call moved above the refusal, the 403's `close` would still balance the count, every existing test would pass, and each refused request would push `lastActivityAt` forward and keep the daemon alive.

**Suggestion**: add a lifetime test: a 2000 ms budget, a wrong `x-accelerator-token` sent every ~500 ms, then assert the idle record still appears and that `last_activity_at_ms` is the start-up time (between fork and `server-info.json`).

---

### `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js:327-337` — The overlapping-request test never checks that the count returns to zero and the daemon goes idle
**Severity**: minor | **Confidence**: medium | **Lens**: Test Coverage

🔵 **Test Coverage**

This pins one half: the short request's end must not arm the timer while the long one runs. It does not pin the other half, that the daemon goes idle once both have ended. A bookkeeping slip under overlap (for example, the count never returning to zero, the leak this design most needs to rule out) would keep the daemon alive and still pass.

**Suggestion**: after `await long`, wait for `daemon.stopRecord(...)` and assert `reason: 'idle'`, `requests_in_flight: 0`, and that `last_activity_at_ms` comes at or after the long request's end.

---

### `skills/design/inventory-design/scripts/playwright/lib/daemon-lifetime.test.js:57-66` — A non-JSON response throws inside the 'end' listener instead of rejecting
**Severity**: minor | **Confidence**: high | **Lens**: Code Quality

🔵 **Code Quality**

`JSON.parse` runs directly in the response's `'end'` handler. An empty or non-JSON body (a dropped connection, say) throws there as an uncaught exception, not through `fail`, so a regression shows up as a process-level error rather than a failure of the test that sent the request. The `send` helpers in `lib/daemon.test.js` wrap this in `try { resolve(...) } catch (e) { reject(e) }`.

**Suggestion**: `res.on('end', () => { try { settle({...}); } catch (error) { fail(error); } });`

---

### `skills/design/inventory-design/scripts/playwright/lib/daemon.js:183` — requestArrived names the wrong moment: it runs only once a request is accepted
**Severity**: suggestion | **Confidence**: medium | **Lens**: Code Quality

🔵 **Code Quality**

`requestArrived` runs only after authentication succeeds. That distinction is what the design depends on, and PROTOCOL.md calls it "accepted". "Arrived" suggests every incoming request, which invites a later move above the auth check (the regression no test currently pins). PROTOCOL.md also switches between "accepted", "its last request" and "from authentication" for the same set.

**Suggestion**: rename it `requestAccepted`, and use "accepted" (or "authenticated") throughout PROTOCOL.md, saying once that refused requests neither count nor restart the idle period.

---

## Per-Lens Results

### Correctness

**Summary**: The in-flight bookkeeping holds for non-pipelined traffic on a single-threaded loop. `close` is registered once per authenticated response, so the count cannot go negative, and the idle timer is armed only at zero and cleared on every arrival, so a request ending cannot race the idle check. The main gap is the single shared wall-clock slot, which an overlapping blocking command can cancel.

**Strengths**: no negative count; no end-vs-idle race; the re-check absorbs libuv's lag; every ending goes through `close`; a re-arm during shutdown is harmless.

**Comments**: overlapping blocking commands clobber the wall clock (major, medium; inline, merged with architecture). `Date.now()` exposed to clock steps (minor, medium; inline, merged with safety). Oversized budget spins re-arming every 1 ms (suggestion; merged into the same inline). A pipelined response never emits `close` (raised as minor, low; **verified on Node v22.23.4 by orchestrator, confidence raised to high**; inline).

**General Findings**: a wall-clock stop record counts the request the backstop already answered (minor; in the summary).

### Safety

**Summary**: The change holds up for the paths `lib/client.js` actually uses: the count cannot drift, unauthenticated traffic is not counted, and the other shutdowns are unchanged. The gaps: browser setup after `chromium.launch` is now bounded only by the client, and the idle arithmetic is exposed to clock steps.

**Comments**: post-launch `ensurePage` steps have no bound (minor, medium; inline). `Date.now()` clock steps and setTimeout overflow (minor, low; merged inline). PROTOCOL.md omits the unbounded setup steps (suggestion; merged into the documentation inline).

### Architecture

**Summary**: A sound move from a timer reset per request to a lifecycle model. The single wall-clock slot is now a structural gap, because idle no longer backs it up.

**Comments**: overlapping blocking requests leave the earlier one with no backstop (major, medium; merged inline). The PROTOCOL bound fails under concurrency (minor; merged into the documentation inline). Idle timer re-armed after shutdown began (suggestion; **dropped**, since `shutdown()` is idempotent and the timer is unref'd, so nothing observable happens, and plan D8 records it).

**General Findings**: "in flight" follows the HTTP response, not the browser operation (minor; folded into the cross-cutting theme and the documentation inline's abandoned-client point; the PR description already acknowledges the behaviour).

### Test Coverage

**Summary**: A strong test-first suite with a deterministic fake browser and lower bounds recorded by the daemon itself. It does not pin that refused requests stay uncounted, and a few bounds and assertions are weaker than they could be.

**Comments**: no unauthenticated-request test (raised as major; **downgraded to minor**, as a regression guard rather than a defect; inline). The overlapping test does not check that the daemon goes idle afterwards (minor; inline). The no-traffic bound is loose (minor; summary). The re-arm branch is exercised only by chance (minor, low; summary). 2000 ms budgets under contention (minor, low; additional). The runtime test's assertion accepts `wall-clock-exceeded` (minor; additional).

**General Findings**: no unit test of the wall-clock stop record (suggestion; summary).

### Code Quality

**Summary**: Small, intention-revealing functions and well-named test allowances. The issues are minor.

**Comments**: `post` helper's JSON.parse escapes as an uncaught exception (minor, high; inline). `requestArrived` → `requestAccepted` (suggestion; inline, merged with documentation's terminology point). `shutdown` bypasses the disarm helpers (suggestion; additional). `lastActivityAt` starts undefined (minor; **dropped**: the listen callback sets it before `armIdleTimer()` runs and before the signal handlers are registered, so no path reads it undefined). Repeated `120000` literal (suggestion; additional). Trailing env argument on `withDaemon` (suggestion; **dropped**: the signature predates the PR, and the PR only uses it). File-header comment (suggestion; additional).

**General Findings**: idle-lifetime state testable only by forking (suggestion; summary). Third copy of the fork harness (minor; **dropped**: a deliberate cost accepted in plan D4).

### Documentation

**Summary**: The stop-record table is accurate field by field. The idle-timeout row overstates and leaves unstated the bounds on a running command, and it omits the abandoned-client case.

**Comments**: bounds named without values (minor, high), "browser acquisition" overstated (minor, medium) and the abandoned-client case undocumented (minor, high), merged into one inline. Inconsistent terms for counted requests (suggestion; merged into the naming inline).

**General Findings**: idle semantics packed into one table cell (suggestion; additional).

---
*Review generated by /accelerator:review-pr*
