---
type: "pr-description"
id: "409"
title: "[PP-1121] Show why a Chromium cold start hung in a failed daemon test"
date: "2026-12-31T18:04:16+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1121"
parent: "work-item:PP-1121"
relates_to: ["work-item:PP-1114", "work-item:PP-1080"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/409"
pr_number: 409
tags: ["design-automation", "playwright", "daemon", "ci", "flakes"]
revision: "633edc89775a154992321ee32fca2a0fb7e2dbe4"
repository: "accelerator"
last_updated: "2026-12-31T19:04:15+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1121] Show why a Chromium cold start hung in a failed daemon test

## Summary

**This is the top of four stacked pull requests: #410, #407, #408 and this
one.** They merge together through this one, which holds the commits of all four
and whose base is `main`. Its list of changed files therefore shows all four.

When a design-automation daemon test fails during its Chromium cold start, the
failure now prints Playwright's launch log and the state of the browser's
processes. Until now it printed neither. On 2026-12-31 a launch hung on `main`
for 30 s
([job 164111336952](https://github.com/atomicinnovation/accelerator/actions/runs/53002326841/job/164111336952))
and held back a prerelease, and nothing in its log says whether Chromium had
even started.

No rule for passing or failing changes, and this does not stop a hang. It
explains the next one.

## What a failed start prints now

Both examples are real failures with a 5 s bound, shortened.

**Stuck**: a real Chromium that cannot hear Playwright. Every process sleeps.

```text
cold start outlasted its bound of 5000ms while waiting on cold-start:
request 6815cad5-… (navigate) began launching Chromium 4855ms ago and has not finished
server-stopped.json: none
browser processes (pid, state, CPU time, elapsed time, name, Chromium type):
  71374  Ss (asleep)  CPU 0:00.06  elapsed 00:05  chrome-headless-  -
  71377  S (asleep)  CPU 0:00.03  elapsed 00:05  chrome-headless-  gpu-process
  71378  S (asleep)  CPU 0:00.02  elapsed 00:05  chrome-headless-  utility
daemon stderr:
  2026-12-31T17:37:37.742Z pw:browser <launching> …/chromium …
  2026-12-31T17:37:37.743Z pw:browser <launched> pid=71374
```

**Slow**: a stand-in browser that is still working. Its process is running.

```text
cold start outlasted its bound of 5000ms while waiting on cold-start:
request bd200629-… (navigate) began launching Chromium 4859ms ago and has not finished
server-stopped.json: none
browser processes (pid, state, CPU time, elapsed time, name, Chromium type):
  70501  Rs (running or ready to run)  CPU 0:04.85  elapsed 00:05  bash  -
daemon stderr:
  2026-12-31T17:37:32.559Z pw:browser <launching> …/spinning …
  2026-12-31T17:37:32.560Z pw:browser <launched> pid=70501
```

## Changes

- **Launch log**: the test supervisor starts its daemons with
  `DEBUG=pw:browser`, and drops an inherited `DEBUG_FILE`, which would send the
  log elsewhere. A failure prints at most the first and last 8000 characters of
  the daemon's stderr.
- **Browser processes**: `browser-processes.js` reads them with `ps`, once,
  after the failure has been decided. The reading is given up after 500 ms. If
  it fails or is late, one line says so and the failure is the same. An aborted
  test reads nothing, because nobody sees its failure.
- **Privacy**: the process list shows the failing daemon's own browser only, and
  no argument except Chromium's `--type`. The launch log does show Chromium's
  command line, which holds no daemon token or auth header. A test checks that
  neither they nor a value from the environment appear.
- **Documentation**: `tasks/README.md` says how to read both.

The daemon that a real crawl runs is unchanged.

## What it cannot tell

- It is one reading, so a slow browser can be caught asleep. "All asleep" means
  most likely stuck, not certainly.
- An uninterruptible wait (`D` on Linux, `U` on macOS) does not settle it: it is
  often for a disk, but a browser stuck in the kernel looks the same.
- Linux shows the state of a process's main thread, and whole seconds of CPU
  time.
- It shows that Chromium waits, not what it waits for.

## Context

- Work item: `meta/work/PP-1121-show-why-a-chromium-cold-start-was-slow-in-the-design.md`
- Plan and its Decision Log:
  `meta/plans/2026-12-30-PP-1121-make-slow-chromium-cold-starts-visible.md`
- Validation:
  `meta/validations/2026-12-30-PP-1121-make-slow-chromium-cold-starts-visible-validation.md`

This is Phases 1 and 2 of the plan. Phase 3, a warning when a run's median cold
start is far above normal, follows as its own pull request. It would not have
caught this hang, because one slow start does not move a median.

## Testing

- [x] Unit lane on macOS: 291 cases
- [x] Runtime lane on macOS, with the real Playwright: 40 cases, and a passing
      run prints neither the log nor the processes
- [x] The two new suites for the processes on Linux, in a local container
- [x] The bare `mise run` and `mise run check` exit 0
- [x] The unit lane on Linux at `016083ca`: 287 cases in
      [the Ubuntu unit job](https://github.com/atomicinnovation/accelerator/actions/runs/53013703628/job/164149550543)
- [ ] The four cases added after that, on Linux: the next Ubuntu unit job

## Notes for Reviewers

- Start with `#diagnose` in `supervised-daemon.js`, which decides when the
  processes are read, then `browser-processes.js`.
- SIGKILL ends a slow `ps`, but not one stuck inside the kernel.
- A pull request has no macOS integration job, so the runtime lane first runs on
  a hosted Mac after the merge.
