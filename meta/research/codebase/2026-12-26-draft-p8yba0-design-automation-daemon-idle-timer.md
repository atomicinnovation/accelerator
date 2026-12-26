---
type: "codebase-research"
id: "2026-12-26-draft-p8yba0-design-automation-daemon-idle-timer"
title: "The design-automation daemon's lifecycle, idle and wall-clock timers, and stop record"
date: "2026-12-26T14:57:28+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "draft-p8yba0"
parent: "work-item:draft-p8yba0"
topic: "The design-automation daemon's lifecycle, idle and wall-clock timers, and stop record"
tags: ["research", "codebase", "design-automation", "playwright-daemon", "idle-timer", "flakes"]
revision: "ed34742d1f5587b5dfaab3ec3836d90b2428469b"
repository: "accelerator"
last_updated: "2026-12-26T14:57:28+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# The design-automation daemon's lifecycle, idle and wall-clock timers, and stop record

**Date**: 2026-12-26T14:57:28+00:00
**Author**: Toby Clemson
**Git Commit**: ed34742d1f5587b5dfaab3ec3836d90b2428469b
**Branch**: jj workspace `flake-daemon` (no bookmark yet)
**Repository**: accelerator

## Research Question

For work item draft-p8yba0: how does the Playwright daemon
(`skills/design/inventory-design/scripts/playwright/lib/daemon.js`) start, serve
requests and shut down; how do its idle and wall-clock timers work; how is
`server-stopped.json` written and who consumes it (including the launcher in
`cli/design-adapters` and `cli/design`); what test harnesses and fake
Playwright fixtures exist; and who calls the daemon in production?

## Summary

- The idle timer is reset in exactly two places: once after the server starts
  listening (`daemon.js:617`) and once when an authenticated request's body has
  finished arriving (`daemon.js:552`). Nothing touches it when a response is
  written, and nothing pauses it while a command runs. Any command that takes
  longer than `ACCELERATOR_PLAYWRIGHT_IDLE_MS` triggers `shutdown('idle')`
  mid-command. This is the defect.
- `shutdown()` writes `server-stopped.json`, removes `server-info.json` and
  `server.pid`, closes the browser and calls `server.close()`, with a 3 s
  forced `process.exit`. A command in flight either errors when the browser
  closes (`internal-error`) or, if its promise never settles, loses its
  connection when the process exits (`socket hang up`). A request that arrives
  afterwards on an open connection gets `daemon-stopping`. These are exactly
  the three CI symptoms.
- Every response path is a write on the Node `http.ServerResponse`: the normal
  `respond()` (`:589`), the raw 400 for invalid JSON (`:554-560`), and the
  wall-clock backstop's `respond()` (`:190`). A response `close` event is a
  single hook that covers all of them, plus a client that disconnects early.
  The 403 authentication refusal happens before the body is read and does not
  reset the idle timer today (unauthenticated traffic cannot keep the daemon
  alive), which the fix should preserve.
- `server-stopped.json` is written by `writeServerStopped(stateDir, reason,
  extra)` in `lib/state.js:43-46` as `{protocol: 1, reason, stopped_at, ...extra}`.
  The wall-clock stop already passes `extra` (`op`, `wall_clock_ms`), so new
  diagnostic fields can be added by passing them through `extra` from
  `shutdown()`, with no change to `state.js`.
- **The launcher never parses `server-stopped.json`.** `cli/design-adapters`
  only deletes it before spawning a fresh daemon (`state.rs:122-124`, called
  from `cli/design/src/executor/launch.rs:108-109`). Additive fields cannot
  affect it.
- The unit lane can host fully deterministic, browser-free daemon tests: it
  forks the real daemon with `ACCELERATOR_PLAYWRIGHT_NS_ROOT` pointed at a fake
  `playwright-core` under `lib/__fixtures__/`. A new fake with a slow `launch`
  and an `evaluate` that runs its expression in Node would drive every timing
  scenario the work item needs.

## Detailed Findings

### Daemon start-up (`lib/daemon.js`)

- Constants are read once at module load: `IDLE_MS` (default 600000, `:26`),
  `WALL_CLOCK_MS` (default 300000, ceiling 1800000, `:27-29`),
  `WALL_CLOCK_GRACE_MS` 2000 (`:35`), `BLOCKING_OPS` (`:41`: navigate,
  snapshot, links, screenshot, evaluate, click, type, wait_for).
- `startDaemon` (`:93`): reads the launcher's identity from the handoff pipe
  (`:97`, `lib/identity-handoff.js`), ensures the state dir, listens on
  `127.0.0.1:0`, writes `server-info.json` and `server.pid` (`:595-615`), arms
  the idle timer (`:617`) and installs SIGTERM/SIGINT handlers (`:619-620`).

### Request lifecycle

The `createServer` handler (`:538-591`):

1. `authenticate(req)` before the body is read (`:541`, `:491-534`); a refusal
   is a raw 403 write and does not reset idle (`:543-546`).
2. On the body's `end` (`:551`), `resetIdle()` (`:552`).
3. Invalid JSON: raw 400 write, return (`:554-560`).
4. `handleRequest(parsed, { onBrowserReady })` (`:567-576`). `onBrowserReady`
   arms the wall-clock backstop for blocking commands only once `ensurePage()`
   has resolved (`:319-320`), so a cold start is never charged to the
   operation.
5. A throw becomes `internal-error` (`:577-578`); `disarmWallClock()` for
   blocking commands (`:587`); `respond(res, 200, result)` (`:589`).

`respond()` (`:162-167`) refuses to write a second body, so the backstop and a
late-finishing operation cannot both answer.

Commands that return before `ensurePage()`: `ping`, `daemon-status`,
`daemon-stop`, a protocol mismatch, and anything arriving once
`shutdownInitiated` is set (`daemon-stopping`, `:309-316`). Everything else,
including unknown commands, launches the browser first.

### Timers

- **Idle** (`resetIdle`, `:151-154`): `clearTimeout` then
  `setTimeout(() => shutdown('idle'), IDLE_MS).unref()`.
- **Wall clock** (`armWallClock`, `:176-193`): a single timer for
  `WALL_CLOCK_MS + WALL_CLOCK_GRACE_MS`; on firing it answers
  `wall-clock-exceeded` through `respond()` and then awaits
  `shutdown('wall-clock', { op, wall_clock_ms })`, which exits with code 2.
  `disarmWallClock` (`:195-198`).

### Shutdown (`:126-147`)

Idempotent through `shutdownInitiated`. Clears both timers, writes
`server-stopped.json` (errors swallowed), removes the server files *before*
closing the browser (so a launcher cannot reuse a dying daemon), closes the
browser, then `server.close()` with a 3000 ms unref'd forced exit.

Interaction with a command in flight:

- If the command's Playwright promise rejects when the browser closes, the
  client gets an `internal-error` envelope (the "empty error result" symptom:
  `navRes.ok` undefined).
- If it never settles, `server.close` waits on the connection and the forced
  exit drops it (`socket hang up`).
- If shutdown runs while `chromium.launch` is pending, `browser` is still null,
  nothing is closed, and the forced exit drops the connection.
- The backstop's response is written before `shutdown('wall-clock')` starts, so
  a response `close` event for it arrives after `shutdownInitiated` is set.

### The stop record (`lib/state.js`)

- `writeServerStopped(stateDir, reason, extra = {})` (`:43-46`) writes
  `{ protocol: 1, reason, stopped_at: <ISO>, ...extra }` atomically
  (`atomicWrite`, `:16-26`). `removeServerFiles` (`:70-74`) leaves it in place.
- `lib/state.test.js:69-78` checks reason, `stopped_at`, an extra field and
  `protocol`.
- Daemon-level tests check only that the file exists: `lib/daemon.test.js:143`
  (daemon-stop) and `:168` (idle, 300 ms budget, no traffic). `test-run.js:322`
  checks `reason: idle` with no traffic; `test-run.js:343` checks the cold start
  is not charged to the wall clock; `test-run.js:400` checks the backstop's
  `wall-clock-exceeded` envelope; `test-run.js:477` checks daemon-stop.

### The launcher (`cli/design-adapters`, `cli/design`)

- `cli/design-adapters/src/state.rs:19` names `server-stopped.json`; it is used
  only by `clear_stop_reason()` (`:122-124`), an idempotent removal.
  `StateStore::read()` reads only `server-info.json` (`:110-113`).
- The port is `cli/design/src/executor/ports.rs:44-50`; the only call is
  `launch.rs:108-109`, under the launcher lock, right before a spawn.
- Tests: `state.rs:279`
  `clearing_the_stop_reason_removes_a_previous_daemon_s_record` (fixture body
  `{"reason":"idle-timeout"}`), and `launch.rs:545`
  `recovery_clears_the_record_and_the_stale_stop_reason_under_the_lock`.
- The launcher spawns the daemon with `env_clear()` and an allowlist
  (`cli/design-adapters/src/process.rs:55-73,154-158`,
  `cli/design-cli/src/executor.rs:554-581`). It never sets the idle or
  wall-clock variables, so production always runs on 600 s idle and 300 s
  wall clock.
- Reuse (`launch.rs:85-136`, `reuse.rs:37-76`) depends on `server-info.json`,
  liveness and start time only.

### Production callers

- `skills/design/inventory-design/SKILL.md:149` pings the executor as a
  preflight and stops the daemon at the end (`:343`).
- `agents/browser-locator.md` (navigate, snapshot, links) and
  `agents/browser-analyser.md` (navigate, snapshot, screenshot, evaluate,
  click, type, wait_for) issue each command through
  `accelerator design executor <cmd>` → `cli/design-cli/src/executor.rs` →
  `node run.js <cmd>` → `lib/client.js` `callRemote`. `callRemote` turns a
  dropped connection into a `connection-failed` envelope (`client.js:102-106`).
- Commands are bounded by the 300 s wall clock; with the 600 s idle budget a
  production idle stop mid-command needs a cold start over 600 s or a
  wall-clock override above the idle budget. The defect is real in production
  but rare; it bites the tests because their budgets are 10 s and 20 s.

### Test harnesses and fixtures

- `test-run.js` and `daemon-runtime.test.js` (integration lane) fork the daemon
  against the real vendored Chromium (`requireRuntime()` in
  `runtime-preflight.js`), with idle budgets of 10000 ms (`test-run.js:85`) and
  20000 ms (`daemon-runtime.test.js:42`).
- `lib/daemon.test.js` (unit lane) forks the real daemon via
  `forkDaemon(dir, extraEnv)` (`:87-106`), supplying the identity handoff on fd
  4, and talks to it with `send()` (`:45-63`) using the test token. Fakes are
  selected with `ACCELERATOR_PLAYWRIGHT_NS_ROOT` set to a directory under
  `lib/__fixtures__/` containing `node_modules/playwright-core/index.mjs`.
- Existing fakes: `fake-playwright` (launch only, used by the loader test),
  `playwright-that-records-its-launch` and
  `playwright-whose-first-interception-fails`. None implements
  `page.evaluate`.
- What a fake must provide for `evaluate` to succeed: `chromium.launch()` →
  browser with `newContext()` and `close()`; context with `newPage()` and
  `newCDPSession()`; a CDP session whose `send('Page.getFrameTree')` returns
  `{ frameTree: { frame: { id } } }`, `send('Fetch.enable')` resolves and
  `on()` is a no-op (`lib/request-interception.js:98-115`); a page with
  `context()` and `evaluate(expression)` (`daemon.js:427-431`).
  `ACCELERATOR_DESIGN_BROWSER_EXECUTABLE` need not be set for a fake.
- `lib/daemon.test.js:350-370` requires every `ACCELERATOR_PLAYWRIGHT_*`
  variable named in `daemon.js` to be documented in `PROTOCOL.md`.

### The test lanes (`tasks/test/`)

- Unit lane (`tasks/test/unit.py:115-183`): globs `lib/*.test.js`
  (non-recursive), floors `_EXPECTED_DESIGN_AUTOMATION_SUITES = 11` and
  `_EXPECTED_DESIGN_AUTOMATION_CASES = 114` (at-least floors, conventionally
  bumped with new tests), fails on any skip, and rejects bare `return;` inside
  test bodies (`design_automation.py:27-73`). `node --test` runs files
  concurrently, tests within a file sequentially unless a suite opts into
  concurrency.
- Integration lane (`tasks/test/integration.py:302-473`): named suites
  `test-run.js` and `daemon-runtime.test.js`, floor
  `_EXPECTED_DESIGN_AUTOMATION_RUNTIME_CASES = 38`.

## Code References

- `skills/design/inventory-design/scripts/playwright/lib/daemon.js:126-147` - `shutdown()`
- `skills/design/inventory-design/scripts/playwright/lib/daemon.js:151-154` - `resetIdle()`
- `skills/design/inventory-design/scripts/playwright/lib/daemon.js:162-167` - `respond()`
- `skills/design/inventory-design/scripts/playwright/lib/daemon.js:176-198` - wall-clock backstop
- `skills/design/inventory-design/scripts/playwright/lib/daemon.js:538-591` - request handler; `resetIdle()` at `:552`
- `skills/design/inventory-design/scripts/playwright/lib/daemon.js:617-620` - start-up idle arm and signal handlers
- `skills/design/inventory-design/scripts/playwright/lib/state.js:43-46` - `writeServerStopped`
- `skills/design/inventory-design/scripts/playwright/lib/daemon.test.js:87-111` - `forkDaemon`, `authed`
- `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/` - fake `playwright-core` trees
- `skills/design/inventory-design/PROTOCOL.md:696` - `ACCELERATOR_PLAYWRIGHT_IDLE_MS` documentation
- `cli/design-adapters/src/state.rs:122-124,279` - stop-record removal and its test
- `cli/design/src/executor/launch.rs:108-109` - the only caller of the removal
- `tasks/test/unit.py:122,126` - unit-lane floors

## Architecture Insights

- The daemon is single-flight by protocol, but nothing in the HTTP server
  enforces it; counting requests in flight keeps an idle fix correct even if
  requests overlapped.
- Response `close` is the natural "request finished" hook: it fires once per
  response whichever path wrote it, and also when a client goes away.
- Recording times the daemon measures itself (shutdown began, last activity)
  lets tests assert lower bounds that contention can only delay, never bring
  forward, which is what makes timing tests deterministic.
- Forking the real daemon against a fake `playwright-core` exercises the real
  timers and HTTP server with no browser, so the timing tests do not depend on
  Chromium's speed under CI contention.

## Historical Context

- `meta/plans/2026-05-06-design-skill-localhost-and-mcp-issues.md` - introduced
  the daemon, its idle timeout and the `server-stopped.json` audit record.
- `meta/plans/2026-08-11-PP-726-design-cli-migration.md` - moved the launcher
  into the Rust CLI; a stale `server-stopped.json` is removed before each spawn.
- `meta/work/PP-778-design-automation-integration-tests-in-ci.md` - origin of
  the integration lane.
- `meta/work/PP-1024-fix-recurring-flakes-and-schedule-time-driven-checks.md` -
  parent flake item.
- `meta/reviews/work/draft-p8yba0-stop-the-design-automation-daemon-runtime-tests-dropping-review-1.md`
  - review of the untrimmed work item.

## Related Research

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md` - macOS CI
  contention context.

## Open Questions

- None blocking. Whether the two already-known failures in the suite are
  premature idle stops is left to the post-merge observation.
