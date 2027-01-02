---
type: "pr-review"
id: "438-review-1"
title: "[PP-1113] Finish taking real waits out of the daemon tests"
date: "2027-01-02T11:38:35+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:438"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "code-quality", "documentation"]
review_number: 1
pr_number: 438
tags: ["design-automation", "daemon", "tests"]
last_updated: "2027-01-02T11:38:35+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #438 - [PP-1113] Finish taking real waits out of the daemon tests

**Verdict:** COMMENT

Four lenses read this change: correctness, test coverage, code quality and documentation. None found a critical or major fault. The tests do what the description says, and every finding in the code is about what happens when a test fails. The review read commit `73848ad5`. The commits after it correct all findings but one, which is left for later.

### Cross-Cutting Themes

- **A daemon that cannot shut down** (flagged by: correctness, code quality, test coverage): the new teardown waited for it without a limit and hid the case's own error.
- **An empty list of processes** (flagged by: correctness, code quality, test coverage): it was read as process 0, and killing that ends the test run.

### Strengths

- ✅ A fixed pause became a wait for the thing it waited for, and 13 copies of the same clean-up became one.
- ✅ A nested run that hangs is now named, shows what it printed, and leaves no daemon.
- ✅ The cases that must keep real time keep the real supervisor.
- ✅ The plan records what was broken on purpose, and says where the lane missed its expected time.

## Inline Comments

### `skills/design/inventory-design/scripts/playwright/lib/daemon.test.js:25` — The teardown waits without limit for a daemon that cannot shut down

**Severity**: minor | **Confidence**: high | **Lens**: correctness, code quality, test coverage

`stop` sends SIGTERM and then awaits the exit with no limit. The daemon arms its forced exit only after `browser.close()` settles, so a close that never ends holds the teardown. The case then reports only its timeout, its own error is lost, and the daemon is left running.

**Suggestion**: wait for a limit, send SIGKILL, and fail the teardown by name.

**Outcome**: Corrected.

---

### `skills/design/inventory-design/scripts/playwright/lib/daemon.test.js:35` — The injected `forkDaemon` shadows a module function that takes other arguments

**Severity**: minor | **Confidence**: high | **Lens**: code quality

A case that forgets to take `forkDaemon` from the helper still finds the module's function, passes its environment as the directory, and forks a daemon that the teardown does not know.

**Suggestion**: give the two functions different names.

**Outcome**: Corrected.

---

### `skills/design/inventory-design/scripts/playwright/lib/daemon.test.js:265` — One case's daemon is outside the teardown

**Severity**: minor | **Confidence**: high | **Lens**: code quality, test coverage

The missing-handoff case forks its daemon by itself, so nothing stops it if it keeps running, which is the fault the case looks for.

**Suggestion**: let the helper's fork take the handoff.

**Outcome**: Corrected.

---

### `skills/design/inventory-design/scripts/playwright/lib/daemon-test-declaration.test.js:39` — An empty pid log is read as process 0

**Severity**: minor | **Confidence**: high | **Lens**: correctness, code quality, test coverage

An empty log gives `[0]`, and `killSurvivors([0])` would end the test run's own process group. `daemon-processes.js` already has a reader that leaves empty lines out.

**Suggestion**: use that reader, under a more general name.

**Outcome**: Corrected.

---

### `meta/plans/2026-12-29-PP-1113-replace-the-controllable-real-waits-with-injected-time.md:1957` — "Pinned by" in D21 and D25 names cases that do not pin them

**Severity**: minor | **Confidence**: high | **Lens**: documentation, test coverage

The declared-test case still passes with the default grace of 5 s, only later. The case of D25 passes with the real supervisor unless a start-up is slow.

**Suggestion**: remove both lines.

**Outcome**: Corrected.

---

### `meta/validations/2026-12-29-PP-1113-replace-the-controllable-real-waits-with-injected-time-validation.md:65` — #418 extended a case, it did not add one

**Severity**: minor | **Confidence**: high | **Lens**: documentation

The plan says that #418 gave an existing case a third nested test. The validation and the pull request's description call it a new case.

**Outcome**: Corrected in both.

---

### `meta/prs/438-description.md:49` — The description leaves out the suite that got slower

**Severity**: minor | **Confidence**: high | **Lens**: documentation

`daemon-test-declaration` went from 11.5 s to 21.4 s, for the reason above. The table shows only its faster case, and the sentence below it says that the other suites take as long as before.

**Outcome**: Corrected.

---

### `meta/prs/438-description.md:55` — "Each changed case fails" claims more than was recorded

**Severity**: minor | **Confidence**: medium | **Lens**: documentation

Without the wait in the teardown, 11 of the 13 changed cases of `daemon.test.js` fail. In the other two the daemon was already leaving.

**Outcome**: Corrected.

---

### `tasks/README.md:3378` — `daemon.test.js` shares only the limit, not the early failure

**Severity**: suggestion | **Confidence**: medium | **Lens**: documentation

The README can be read as if a daemon of `daemon.test.js` that exits early also fails its case at once, with its stderr. It does not.

**Outcome**: Corrected.

---

### `skills/design/inventory-design/scripts/playwright/lib/daemon.test.js:31` — Two helpers now fork a daemon in nearly the same way

**Severity**: suggestion | **Confidence**: medium | **Lens**: code quality, test coverage

`withForkedDaemons` does nearly what `withDaemon` does, without the early failure and the stderr.

**Suggestion**: move these cases onto `withDaemon` later.

**Outcome**: Left for later, and listed in the plan.

## Per-Lens Results

### Correctness

**Summary**: The logic is sound on every path that was traced. Two minor faults, both only when a test fails: the teardown without a limit, and the empty list of processes.

### Test Coverage

**Summary**: No case loses an assertion. The gaps are on the paths of a failing test, and no assertion covers the nested suite's shorter grace, so D21 should not claim one.

### Code Quality

**Summary**: Repeated clean-up became one helper, and a fixed sleep became a wait for the exit. What remains is small: a second reader of the same file, a shadowed name, and the teardown.

### Documentation

**Summary**: Limits, counts and medians agree with the code. Some statements about #418 and about what was proved were wrong or went too far.
