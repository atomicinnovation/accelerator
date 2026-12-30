---
type: "pr-review"
id: "379-review-1"
title: "[PP-1114] Stop charging a daemon test's Chromium cold start to its deadline"
date: "2026-12-30T04:10:57+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:379"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "documentation", "safety"]
review_number: 1
pr_number: 379
tags: ["build-system", "design-automation", "tests"]
last_updated: "2026-12-30T04:10:57+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #379 - [PP-1114] Stop charging a daemon test's Chromium cold start to its deadline

**Verdict:** COMMENT

The change does what it sets out to do. The deadline arithmetic is a small pure module, every supervised failure still arrives at least 1 s before the `node --test` timeout, and no path was found on which a hang goes unreported. There are no critical or major findings. The narrow gaps are a failed cold start whose extension is withdrawn, overlapping cold starts counted twice, and two new tests with less slack than the lane's own contention allowance.

### Can a hang hide, or take too long to fail?

- **A hung cold start** fails at 32 s, naming `cold-start`. For the 30 s tests that is about 3 s later than before, and for the 10 s tests about 23 s later.
- **A hung command or test body** gets only the time its cold starts really spent, and none if there was no cold start. The exception is overlapping cold starts, which no runtime test has.
- **Chromium hanging in every test** takes the slower suite from 619 s to 672 s plus start-ups. The two suites run side by side, so the lane grows by about a minute.

### Cross-Cutting Themes

- **A cold start that ends in an error** (flagged by: correctness, architecture, code quality, test coverage, documentation). It extends the deadline while its request is pending and stops counting once it is answered. No supervisor test covers it, and the README does not mention it.
- **Wall-clock cold starts against a monotonic deadline** (flagged by: correctness, test coverage). The two clocks are settled (D6). What is missing is a floor at zero.
- **Time margins in the new tests** (flagged by: test coverage). Two cases rely on 3 s and about 1 s, where the lane allows 5 s for contention.

### Tradeoff Analysis

- **Tolerance vs detection**: the 32 s bound removes false failures but also hides a slowdown that stays below it. Keep the bound, and consider a non-failing signal.

### Strengths

- ✅ `DaemonDeadline` takes its clock readings and cold starts as arguments, so its boundaries (11999/12000 ms, bound `0`, the 1 ms floor) are tested without waiting.
- ✅ One bound per supervision (D4) keeps the nested limits in order: deadline plus bound, then `node --test`, then the daemon's own 180 s budget.
- ✅ A missing or unreadable record counts as no cold start, so the supervision falls back to its original deadline.
- ✅ The two launches that never finish pin the bound from both sides, and both exclude a failure at the deadline.
- ✅ The new failure settles through the same path as before, so SIGTERM, SIGKILL and browser clean-up still apply.
- ✅ The default bound of `0` leaves the warm-up's deadline and messages unchanged.

### General Findings

- 🔵 **Safety** (minor): The suites' `node --test` run has no overall cut-off, and the job has no `timeout-minutes`. This predates the PR, but the longest the per-test limits allow for `daemon-runtime.test.js` roughly doubles, from 619 s to 1291 s, if every cold start takes almost 32 s and its command then hangs. A follow-up could pass a `timeout` to the suites' `context.run`, as the warm-up does.
- 🔵 **Test Coverage** (suggestion): The unit lane's start-up burst was sized at 21 suites and is now 23, with seven more concurrent daemons. The new suites mostly sleep, so the risk is probably small, but the lane's wall time on a developer's machine does not show it. Read this PR's macOS unit job with that in mind.

### Additional Findings

- 🔵 `skills/design/inventory-design/scripts/playwright/supervised-daemon.js:348` — No supervisor test has more than one wait pending during a cold start (Test Coverage, minor). Reading only the latest wait in `#pendingColdStarts` would leave every test green. One case with a warm daemon and a second whose launch never returns would pin it.
- 🔵 `meta/work/PP-1114-stop-mid-lane-chromium-cold-starts-failing-the-design.md:51` — The "mid-lane" definition contradicts the Findings (Documentation, minor). It excludes each file's first daemon test, which is a `ping` that launches nothing. So every cold start is mid-lane, and PP-1080's first-or-mid-lane check can never yield "first". "First browser test" is probably meant.
- 🔵 `meta/prs/379-description.md:61` — The 250 ms re-check does not start with the cold start (Documentation, minor). The first check comes at the earlier of the deadline and the bound. Polling follows only if a cold start is running then.
- 🔵 `tasks/test/design_automation.py:130` — The guard accepts a direct `superviseDaemons` call (Safety, suggestion). Its default bound is `0`. This is a gap beyond the ones D1 and D3 record. The README's "so that no test escapes" and the description's "No runtime test can escape the bound" claim more than the guard gives.
- 🔵 `skills/design/inventory-design/scripts/playwright/supervised-daemon.js:41` — `DaemonDeadlinePassed` now needs its caller to word its headline (Code Quality, suggestion). `browser-warm-up.test.js` hand-writes that wording, so it would stay green if production's changed.
- 🔵 `skills/design/inventory-design/scripts/playwright/daemon-deadline.js:5` — `coldStartSpentBy` belongs beside `coldStartOf` (Architecture, suggestion). Two modules now read the daemon's stamps, and their rules already differ (see the first inline comment).

## Inline Comments

### `skills/design/inventory-design/scripts/playwright/supervised-daemon.js:478-482` — A failed cold start loses its extension once it is answered

**Severity**: minor | **Confidence**: high | **Lens**: Correctness, Architecture, Code Quality, Test Coverage, Documentation

While a request is pending, `coldStartSpentBy` counts its cold start even if the acquisition fails (`pageReady ?? answered`). Once it is answered, `#send` remembers it only if `coldStartOf` finds all four stamps, and a failed acquisition never stamps `page_ready_at_ms`. The extension already granted is withdrawn.

Reproduced against the fake browser with a 3 s deadline, a 12 s bound and an acquisition that fails after 4 s. The daemon answers `browser-acquisition-timeout`, the body carries on, and the supervision fails at 4.26 s with `daemon deadline of 3000ms, extended by 0ms of cold start (bound 12000ms) passed`.

**Impact**: Several runtime tests ignore the answer to their first `navigate`, and the daemon launches afresh on the next command. After a launch that fails slowly, the retry gets no time, and the message hides the launch that failed. It takes a slow launch that then errors, so it is rare. The base would have failed the same test, so this is not a regression.

This departs from the plan's Phase 1 and 2 text ("not remembered once answered"), but not from any of D1–D9. `tasks/README.md` states the extension without this exception.

**Suggestion**: Use one definition in both places and keep `coldStartOf` for the diagnostic. The total stays capped, so D4 holds. Write the failing supervisor test first: a failed acquisition, then another command.

```js
const record = readRequestPhases(daemon.stateDir);
this.#answeredColdStarts.push(coldStartSpentBy(record, requestId, Date.now()));
const coldStart = coldStartOf(record, requestId);
if (coldStart) this.#options.onColdStart(coldStart);
```

If forgetting it is intended, record why in the Decision Log and say so in the README.

---

### `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/daemon-test-declaration/slow-cold-starts.js:10-11` — This test must pass, but leaves 3 s for a contended start-up

**Severity**: minor | **Confidence**: medium | **Lens**: Test Coverage

The 4000 ms timeout gives a 3000 ms daemon deadline, and only the cold start extends it. The fork, the start-up, the request and the navigation must all fit in 3 s, against the lane's own `CONTENTION_ALLOWANCE_MS` of 5000 ms. The unit lane starts all 23 suites at once, so this daemon forks close to the start-up burst.

**Impact**: Start-up takes under 0.1 s on an idle machine, so the risk is low. But a runner slow by an amount the lane says it tolerates would fail this test in `start-up`: a new load-dependent failure in a PR that removes one.

**Suggestion**: `{ timeout: 6000 }`. The 5000 ms deadline leaves the full allowance and is still shorter than the 6000 ms launch, so the test stays red with the bound at `0` and takes no longer.

---

### `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-cold-start.test.js:163` — The no-bound case races its own launch

**Severity**: minor | **Confidence**: medium | **Lens**: Test Coverage

The case expects a failure in `cold-start` at the 6000 ms deadline, but the launch finishes by itself after 7000 ms. The daemon is a separate process and keeps going while the test process is stalled, so the margin is about 1 s plus start-up. `assertArrivedAtItsBound` allows the failure to arrive up to 5 s late.

**Impact**: If the test process is descheduled for a little over a second around the deadline, the late check reads a record that already has `page_ready_at_ms`. The phase is then no longer `cold-start`, and the case fails although the supervisor behaved correctly.

**Suggestion**: Start this daemon with `LAUNCH_THAT_NEVER_RETURNS`, already imported here. The race goes, and the duration and assertions stay as they are.

---

### `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-cold-start.test.js:62-79` — "…and the next" would pass if answered cold starts were forgotten

**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

No check runs during the second command. The last polling check, just after page ready, sees 7500 ms of the 12000 ms bound spent, so `nextCheckInMs` arms the next one about 4500 ms later. Both commands finish within about 2500 ms. The closing `elapsed > deadlineMs` assertion is also always true, because the launch alone lasts `deadlineMs`.

**Impact**: Deleting `this.#answeredColdStarts.push(...)` would leave this test green, so its name claims more than it pins. The next test, "a command after a cold start gets the deadline and exactly the cold start spent", does catch that deletion, so the behaviour itself is covered.

**Suggestion**: Limit the name and body to the cold start's own command, and drop the warm command and the elapsed-time assertion.

---

### `skills/design/inventory-design/scripts/playwright/daemon-deadline.js:18-20` — Overlapping cold starts are summed, so shared time counts twice

**Severity**: minor | **Confidence**: high | **Lens**: Correctness

When two daemons start cold together, each second of elapsed time counts as two. The bound is then spent in half its length, and the outcome depends on when a check happens to run.

Reproduced with a 6 s bound and 4 s launches:

- 2.5 s deadline, one daemon: passes in 4.1 s.
- 2.5 s deadline, two daemons at once: fails after 3.1 s with `cold start outlasted its bound of 6000ms`, and evidence that the launch began 3051 ms ago.
- 6 s deadline, two daemons at once: passes, because the first check comes after both have finished.

In the other direction, two finished 4 s launches extend a 3 s deadline by 8010 ms for about 4 s of real delay, so a later hang takes 4 s too long to fail.

**Impact**: No runtime test starts two daemons, so nothing fails today. The first that does could get a false failure whose message contradicts its own evidence.

This touches **D4** without disputing its single bound: D4 accepts that several cold starts share one bound, but does not mention that overlapping time counts twice.

**Suggestion**: Either measure the time during which at least one cold start was running, by merging the intervals, or add the double count to D4's recorded cost and leave it until a test needs it.

---

### `skills/design/inventory-design/scripts/playwright/daemon-deadline.js:33-35` — A wall clock set back makes the extension negative

**Severity**: suggestion | **Confidence**: high | **Lens**: Correctness, Test Coverage

`spentMs` is a difference between two wall-clock readings with no floor, and `extensionMs` caps the sum only from above. With a cold start stamped at 20000 and a clock now reading 12000, `extensionMs` returns `-8000` and a 6 s deadline has `-2000` ms left at its very start.

**Impact**: A clock step during a cold start is rare, but it would fail a healthy test early with `extended by -8000ms of cold start`. The single timer this replaces could not be shortened that way.

This does not contradict **D6**: the daemon's stamps can stay on `Date.now()`. D6 and its test cover a clock change that postpones the deadline, not one that brings it forward.

**Suggestion**: Floor each cold start's `spentMs` at 0, including the `totalMs` that `#send` remembers, with an instant case in `daemon-deadline.test.js`.

---

### `tasks/README.md:2999` — The runner's first launch is not its slowest

**Severity**: minor | **Confidence**: high | **Lens**: Documentation

PP-1114's own evidence says otherwise. In the three failed jobs the warm-up's whole cold start took 2858 to 3817 ms, while later launches were still unfinished after 25999 and 26749 ms.

**Impact**: Someone diagnosing a `cold-start` failure would conclude that the warm-up had already absorbed the worst launch, which is the assumption this PR corrects.

**Suggestion**: Drop ", its slowest,".

---

### `tasks/README.md:3013-3015` — The suites' first tests launch no browser

**Severity**: minor | **Confidence**: high | **Lens**: Documentation

Both suites open with a `ping`, which launches no browser, as the work item's Findings say. `test-run.js` opens with two.

**Impact**: A reader checking whether a `cold-start` failure followed from a failed warm-up would look at tests that cannot fail that way.

**Suggestion**: "each suite's first browser test" instead of "the suites' first tests".

---

### `meta/prs/379-description.md:63` — A test body that hangs is not cut off 32 s later

**Severity**: minor | **Confidence**: high | **Lens**: Documentation

The description says that a test body that ignores its supervision is cut off by `node --test` up to 32 s later. `superviseDaemons` returns the supervision's own promise, which `#checkDeadline` rejects at the daemon deadline whatever the body is doing. The PR's clock test shows it: a body of `() => new Promise(() => {})` is rejected at its 500 ms deadline. A body that blocks the event loop stops both timers alike.

This contradicts the **Cost recorded for D7**, which makes the same claim. The decision itself stands, and is cheaper than recorded.

**Impact**: Reviewers are told of a 32 s cost that a hung body does not incur, and the README describes the failure correctly.

**Suggestion**: Drop the second half of the sentence here and in the live PR description, and correct D7's cost with a superseding entry.

---

### `skills/design/inventory-design/scripts/playwright/daemon-test-declaration.js:7` — A large slowdown below the bound now passes with no signal

**Severity**: minor | **Confidence**: medium | **Lens**: Safety

Every daemon test now tolerates any cold start that finishes within 32 s, and nothing reads the `# cold start` lines the lane prints. Against a median of 3.0 s and a 99th percentile of 8.0 s, a regression to, say, 25 s in every test would stay green. Before, tests with a 10, 15 or 20 s timeout failed once a cold start passed about 9, 14 or 19 s.

This does not dispute the 32 s bound (**D8**): it asks for a signal below it.

**Impact**: A slowdown from a Chromium or Playwright bump could add minutes to the lane and be seen only by someone reading the log.

**Suggestion**: As a follow-up, have the lane raise a non-failing annotation when the run's median cold start is far above normal. It already holds the TAP, and `tasks/shared/workflow_annotations.py` has `annotate`.

## Findings Dropped or Changed

- **A second request to one daemon during its cold start hides the first's cold start.** Reproduced, but dropped: the plan rules concurrent commands to one daemon out of scope, and no runtime test sends them.
- **The plan contradicts itself on a retried cold start** (documentation). Merged into the finding about failed cold starts, which settles the wording either way.
- **A test body that ignores its supervision** (documentation). Lowered from major to minor: it misstates a cost, and the code does better than the text says.
- **Overlapping cold starts** (correctness). Raised from suggestion to minor, because the false failure was reproduced.

## Per-Lens Results

### Architecture

**Summary**: The structure is sound: a pure deadline module, with timers, file reads and failure reporting left in the supervision. Two definitions of a request's cold start have appeared.

**Comments**:
- `skills/design/inventory-design/scripts/playwright/supervised-daemon.js:478` — A failed cold start loses its extension once it is answered (minor, high confidence)
- `skills/design/inventory-design/scripts/playwright/daemon-deadline.js:5` — `coldStartSpentBy` belongs beside `coldStartOf` (suggestion; summary only)

### Code Quality

**Summary**: Well structured, with names that carry the domain. The two points are the duplicated rule for what a cold start has spent and failure wording that callers now assemble.

**Comments**:
- `skills/design/inventory-design/scripts/playwright/supervised-daemon.js:478` — A failed cold start loses its extension once it is answered (minor, high confidence)
- `skills/design/inventory-design/scripts/playwright/supervised-daemon.js:41` — `DaemonDeadlinePassed` now needs its caller to word its headline (suggestion; summary only)

### Test Coverage

**Summary**: Strong arithmetic coverage, and real forked daemons with mostly generous margins. Two new tests leave less than the contention allowance, one does not check the second half of its name, and overlapping daemons, a failed cold start and a clock set back have no test.

**Comments**:
- `skills/design/inventory-design/scripts/playwright/supervised-daemon.js:478` — A failed cold start loses its extension once it is answered (minor, high confidence)
- `skills/design/inventory-design/scripts/playwright/lib/__fixtures__/daemon-test-declaration/slow-cold-starts.js:10` — This test must pass, but leaves 3 s for a contended start-up (minor, medium confidence)
- `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-cold-start.test.js:163` — The no-bound case races its own launch (minor, medium confidence)
- `skills/design/inventory-design/scripts/playwright/lib/supervised-daemon-cold-start.test.js:62` — "…and the next" would pass if answered cold starts were forgotten (minor, high confidence)
- `skills/design/inventory-design/scripts/playwright/daemon-deadline.js:33` — A wall clock set back makes the extension negative (suggestion, high confidence)
- `skills/design/inventory-design/scripts/playwright/supervised-daemon.js:348` — No supervisor test has more than one wait pending during a cold start (minor; summary only)

**General Findings**:
- The unit lane's start-up burst was sized at 21 suites and is now 23, with seven more concurrent daemons. The new suites mostly sleep, so the risk is probably small, but the lane's wall time on a developer's machine does not show it. Read this PR's macOS unit job with that in mind.

### Correctness

**Summary**: The arithmetic and the check scheduling are sound for what the lane does today: one daemon and one cold start per test. No hang escapes the declared timeout less 1 s plus the bound. The findings need a failed launch, overlapping daemons or a clock step.

**Comments**:
- `skills/design/inventory-design/scripts/playwright/supervised-daemon.js:478` — A failed cold start loses its extension once it is answered (minor, high confidence)
- `skills/design/inventory-design/scripts/playwright/daemon-deadline.js:18` — Overlapping cold starts are summed, so shared time counts twice (minor, high confidence)
- `skills/design/inventory-design/scripts/playwright/daemon-deadline.js:33` — A wall clock set back makes the extension negative (suggestion, high confidence)

### Documentation

**Summary**: The README's account of the deadline, the bound and the failure order matches the code, and the evidence numbers agree across the documents. The inaccuracies are narrow.

**Comments**:
- `skills/design/inventory-design/scripts/playwright/supervised-daemon.js:478` — A failed cold start loses its extension once it is answered (minor, high confidence)
- `tasks/README.md:2999` — The runner's first launch is not its slowest (minor, high confidence)
- `tasks/README.md:3013` — The suites' first tests launch no browser (minor, high confidence)
- `meta/prs/379-description.md:63` — A test body that hangs is not cut off 32 s later (minor, high confidence)
- `meta/work/PP-1114-stop-mid-lane-chromium-cold-starts-failing-the-design.md:51` — The "mid-lane" definition contradicts the Findings (minor; summary only)
- `meta/prs/379-description.md:61` — The 250 ms re-check does not start with the cold start (minor; summary only)

### Safety

**Summary**: The hang protection survives. If Chromium hangs in all 33 browser tests, the slower suite takes 672 s plus start-ups, against 619 s before. The new gap is a large slowdown that finishes within the bound.

**Comments**:
- `skills/design/inventory-design/scripts/playwright/daemon-test-declaration.js:7` — A large slowdown below the bound now passes with no signal (minor, medium confidence)
- `tasks/test/design_automation.py:130` — The guard accepts a direct `superviseDaemons` call (suggestion; summary only)

**General Findings**:
- The suites' `node --test` run has no overall cut-off, and the job has no `timeout-minutes`. This predates the PR, but the longest the per-test limits allow for `daemon-runtime.test.js` roughly doubles, from 619 s to 1291 s, if every cold start takes almost 32 s and its command then hangs. A follow-up could pass a `timeout` to the suites' `context.run`, as the warm-up does.
