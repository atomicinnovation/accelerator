---
type: "pr-review"
id: "409-review-1"
title: "[PP-1121] Show why a Chromium cold start hung in a failed daemon test"
date: "2026-12-31T18:20:00+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:409"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "security"]
review_number: 1
pr_number: 409
tags: []
last_updated: "2026-12-31T18:20:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #409 - [PP-1121] Show why a Chromium cold start hung in a failed daemon test

**Verdict:** COMMENT

**All three findings were fixed before the merge.** This review read `016083ca`. The fixes are in 5707485b, 42c61c07 and e33c6d14, and #409 merged on 31 December 2026 at `c6e7b9d5`. The line numbers below are those of `016083ca`.

Safe to merge once the unit jobs still running on this head are green. No critical or major finding; two minor ones and one suggestion, all possible as a follow-up. The change does what it says: a hung cold start now shows how far the launch got and what the browser's processes were doing, without changing which failure is reported. It touches tests, test support, task floors and documentation only: `run.js` and the daemon import none of it.

Reviewed for correctness, test coverage and security.

### What was tried

- **Lanes, on a busy Mac (load 50 to 70)**: the whole unit lane three times, 287 of 287 each time; both runtime suites with the real Playwright 1.64.1, 40 of 40. Passing runs print neither the log nor the processes. The two new suites also pass in a Linux container.
- **Evidence that is late**: with the reading blocked for 4 s, well past `node --test`'s own timeout, the test still failed with the original cold-start error and its evidence.
- **Evidence that fails**: a missing `ps` and a `ps` that exits 1 each become one line.
- **A flood**: a stand-in browser that wrote 28 MB to stderr gave a message of about 16 000 characters, with both ends kept.
- **Leaks**: with canary values in the environment, in the auth header, in the daemon token and in the arguments of an unrelated process with `--type=renderer`, none appeared in a failure.
- **Right daemon**: with a healthy and a hung daemon side by side, only the hung one's browser was listed.

### Strengths

- ✅ The failure is decided before anything is read, and every way the reading can fail ends in one line.
- ✅ `DEBUG` and `DEBUG_FILE` are set after the inherited environment, so a shell cannot bring in `pw:protocol`, which records the auth header.
- ✅ The process list takes only `--type` from a command line, and asks for the command lines of the browser's own processes alone.
- ✅ Recorded `ps` output from both systems is tested on each, beside cases that use the system's own `ps`.

### General Findings

- 🔵 **Correctness**: `.accelerator/state/integrations/linear/last-sync.json` is a single line, and #408 changes it too. A three-way merge of the two versions conflicts, so whichever lands second must be brought up to date and keep both entries. No other file is shared, and #408 changes no case floor.
- 🔵 **Security**: the launch log shows full paths, such as the browser's and the temporary profile's, so a failure on a developer's machine can show a user name. On a hosted runner that is only the runner's account. Worth knowing before pasting a local failure somewhere public.

### What a reader still could not tell

What a sleeping browser waits for; whether one instant was typical; and what the rest of the machine was doing at that moment.


## Inline Comments

### `skills/design/inventory-design/scripts/playwright/browser-processes.js:9` — `U` and `D` do not only mean a disk
**Severity**: minor | **Confidence**: high | **Lens**: Correctness

`ps` defines `U` on macOS as "a process in uninterruptible wait", and `D` on Linux as uninterruptible sleep, usually but not always for IO. Any wait inside the kernel shows this way.

**Impact**: the README tells the reader that such a process is slow and "would go on if it could". A browser stuck inside the kernel, which is one possible cause of the hang this change exists to explain, would be printed as `waiting for a disk` and read as slow.

**Suggestion**: print `in an uninterruptible wait, often for a disk`, and let `tasks/README.md` say that this state alone does not settle slow or stuck.

**Fixed** in 5707485b, before the merge.

---

### `skills/design/inventory-design/scripts/playwright/supervised-daemon.js:106` — The forced kill now depends on the display columns
**Severity**: minor | **Confidence**: high | **Lens**: Correctness

`#killWithItsBrowser` needs only `pid`, `ppid` and `pgid`, and used to ask for only those. It now shares the reading that also asks for `state`, `time`, `etime` and `ucomm`. If a `ps` refuses one of them, the error becomes an empty table and the wedged browser is left running, with no message.

I tried this with BusyBox `ps` in an Alpine 3.21 container: the old column list works, and the new one exits 1 with `bad -o argument 'state'`. CI's macOS and Ubuntu accept both, so nothing breaks there today.

**Suggestion**: let the caller choose the columns, and keep the kill path on `pid=,ppid=,pgid=`.

**Fixed** in 42c61c07, before the merge.

---

### `skills/design/inventory-design/scripts/playwright/supervised-daemon.js:399` — An aborted test still reads the processes
**Severity**: suggestion | **Confidence**: high | **Lens**: Correctness

`!this.#closure` covers a supervision that has settled, but `#stopOnAbort` stops the daemons without settling it. The destroyed request then comes back through `#send`, and the processes are read for a failure nobody will see. I confirmed one reading after an abort, with an injected `readBrowserProcesses`.

**Impact**: small. It needs `node --test`'s own timeout to fire before the supervisor's, and costs at most about 500 ms of blocked event loop.

**Suggestion**: also skip the reading when `this.#options.signal?.aborted`, with a case beside "when the test ends with a cold start still running".

**Fixed** in e33c6d14, before the merge.

## Per-Lens Results

One reviewer applied the three lenses in turn, without separate agents.

### Correctness

**Summary**: The evidence cannot replace or lose the first error. The three inline comments are from this lens.

**General Findings**: the shared `last-sync.json` line conflicts with #408. A pid used again between the daemon's death and the reading could list a stranger's children; the window is too short to matter, and only names and a `--type` would show.

### Test Coverage

**Summary**: The new cases cover a `ps` that is late, a daemon that is gone or a zombie, a reading that throws, no processes, and each case where nothing may be read. No finding.

**General Findings**: a `ps` that is missing, and one that floods its buffer, have no case of their own; both take the path of the case whose reading throws.

### Security

**Summary**: No canary reached a failure message. Paths can.

**General Findings**: the note on user names in local failures, above.

---
*Review generated by /accelerator:review-pr*
